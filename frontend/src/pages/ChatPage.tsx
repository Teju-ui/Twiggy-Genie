import { ChefHat, History, Loader2, Mic, MicOff, Plus, Send, User as UserIcon, UtensilsCrossed, Volume2, VolumeX } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { CartPanel } from "../components/CartPanel";
import { OrderPreviewCard } from "../components/OrderPreviewCard";
import { ToolTraceList } from "../components/ToolTraceList";
import { useAuth } from "../hooks/useAuth";
import { api, ApiError } from "../services/api";
import type {
  Cart,
  ConversationSummary,
  OrderPreview,
  ToolTraceItem,
} from "../types/api";

interface ChatBubble {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_trace?: ToolTraceItem[];
}

function getTimeOfDayPrompts(): string[] {
  const hr = new Date().getHours();
  if (hr < 11) {
    return [
      "Order a light South Indian breakfast under ₹250",
      "Teekha veg khana 300 ke andar bhejo, bina peanut ke",
      "Make it two",
      "Track my order",
    ];
  }
  if (hr < 16) {
    return [
      "Order something spicy vegetarian under ₹300, no peanuts, within 30 minutes",
      "Teekha veg lunch 300 ke andar bhejo",
      "Show my cart",
      "Track my order",
    ];
  }
  if (hr < 20) {
    return [
      "Suggest evening street food or snacks under ₹200",
      "Teekha veg khana 300 ke andar bhejo, bina peanut ke",
      "Make it two",
      "Track my order",
    ];
  }
  return [
    "Order a comforting dinner under ₹350 within 30 minutes",
    "Teekha veg khana 300 ke andar bhejo, bina peanut ke",
    "Find something less spicy",
    "Track my order",
  ];
}

const SUGGESTED_PROMPTS = getTimeOfDayPrompts();

export function ChatPage() {
  const { profile } = useAuth();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatBubble[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [cart, setCart] = useState<Cart | null>(null);
  const [cartEta, setCartEta] = useState<number | null>(null);
  const [cartLoading, setCartLoading] = useState(false);
  const [pendingPreview, setPendingPreview] = useState<OrderPreview | null>(null);
  const [placedOrderId, setPlacedOrderId] = useState<string | null>(null);
  const [listening, setListening] = useState(false);
  const [voiceOut, setVoiceOut] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const refreshCart = useCallback(async () => {
    try {
      const c = await api.getCart();
      setCart(c);
      if (c.restaurant_id) {
        const rest = await api.getRestaurant(c.restaurant_id);
        setCartEta(rest.estimated_eta_mins);
      } else {
        setCartEta(null);
      }
    } catch {
      // non-fatal cart refresh error
    }
  }, []);

  const loadConversations = useCallback(async () => {
    try {
      const list = await api.listConversations();
      setConversations(list);
    } catch {
      // non-fatal
    }
  }, []);

  useEffect(() => {
    refreshCart();
    loadConversations();
  }, [refreshCart, loadConversations]);

  const handleSelectConversation = async (convId: string) => {
    setError(null);
    setActiveConvId(convId);
    setPendingPreview(null);
    setPlacedOrderId(null);
    try {
      const detail = await api.getConversation(convId);
      setMessages(
        detail.messages.map((m) => ({
          id: m.id,
          role: m.role === "user" ? "user" : "assistant",
          content: m.content,
          tool_trace: m.tool_results || undefined,
        }))
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load conversation.");
    }
  };

  const handleNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setPendingPreview(null);
    setPlacedOrderId(null);
    setError(null);
  };

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || sending) return;

    setError(null);
    setSending(true);
    setInput("");

    const tempUserId = `u-${Date.now()}`;
    setMessages((prev) => [...prev, { id: tempUserId, role: "user", content: trimmed }]);

    try {
      const res = await api.chatWithGenie(trimmed, activeConvId);
      setActiveConvId(res.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: res.reply,
          tool_trace: res.tool_trace,
        },
      ]);
      setPendingPreview(res.pending_preview);
      if (res.latest_order && typeof res.latest_order.order_id === "string") {
        setPlacedOrderId(res.latest_order.order_id);
      }
      if (voiceOut && typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(res.reply);
        utter.lang = "en-IN";
        window.speechSynthesis.speak(utter);
      }
      await refreshCart();
      await loadConversations();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to reach Genie agent.");
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  const toggleVoiceInput = async () => {
    if (listening && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setListening(false);
      return;
    }

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("Microphone recording is not supported in this browser.");
      return;
    }

    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          audioChunksRef.current.push(e.data);
        }
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: recorder.mimeType || "audio/webm" });
        if (blob.size < 100) {
          setError("Recording was too short. Tap Mic, speak, then tap Mic again to send.");
          return;
        }
        setSending(true);
        setVoiceOut(true);
        try {
          const res = await api.voiceWithGenie(blob, activeConvId);
          setActiveConvId(res.conversation_id);
          setMessages((prev) => [
            ...prev,
            { id: `u-${Date.now()}`, role: "user", content: res.transcript || "🎤 Voice message" },
            {
              id: `a-${Date.now() + 1}`,
              role: "assistant",
              content: res.reply,
              tool_trace: res.tool_trace,
            },
          ]);
          setPendingPreview(res.pending_preview);
          if (res.latest_order && typeof res.latest_order.order_id === "string") {
            setPlacedOrderId(res.latest_order.order_id);
          }
          if (typeof window !== "undefined" && "speechSynthesis" in window) {
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(res.reply);
            utter.lang = "en-IN";
            window.speechSynthesis.speak(utter);
          }
          await refreshCart();
          await loadConversations();
        } catch (err) {
          setError(err instanceof ApiError ? err.message : "Voice ordering failed.");
        } finally {
          setSending(false);
        }
      };

      recorder.start();
      setListening(true);
    } catch {
      setListening(false);
      setError("Microphone access denied. Please allow mic permission in your browser.");
    }
  };

  const handleUpdateQty = async (dishId: string, qty: number) => {
    setCartLoading(true);
    try {
      const updated = await api.updateCartItem(dishId, qty);
      setCart(updated);
      setPendingPreview(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update cart.");
    } finally {
      setCartLoading(false);
    }
  };

  const handleRemoveItem = async (dishId: string) => {
    setCartLoading(true);
    try {
      const updated = await api.removeCartItem(dishId);
      setCart(updated);
      setPendingPreview(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not remove item.");
    } finally {
      setCartLoading(false);
    }
  };

  const handleClearCart = async () => {
    setCartLoading(true);
    try {
      const updated = await api.clearCart();
      setCart(updated);
      setCartEta(null);
      setPendingPreview(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not clear cart.");
    } finally {
      setCartLoading(false);
    }
  };

  const defaultAddress = profile?.addresses.find((a) => a.is_default) || profile?.addresses[0];

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Conversation History Sidebar */}
        <aside className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm lg:col-span-3">
          <button
            type="button"
            onClick={handleNewChat}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#FC8019] px-3.5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#e86c08]"
          >
            <Plus className="h-4 w-4" />
            New Order Chat
          </button>

          <div className="mt-4 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-stone-400">
            <History className="h-3.5 w-3.5" />
            Recent Chats
          </div>

          <ul className="mt-2 max-h-64 space-y-1 overflow-y-auto lg:max-h-[460px]">
            {conversations.length === 0 ? (
              <li className="py-4 text-center text-xs text-stone-400">No conversations yet.</li>
            ) : (
              conversations.map((c) => (
                <li key={c.id}>
                  <button
                    type="button"
                    onClick={() => handleSelectConversation(c.id)}
                    className={`w-full truncate rounded-xl px-3 py-2 text-left text-xs font-medium transition ${
                      activeConvId === c.id
                        ? "bg-orange-50 text-[#c25106]"
                        : "text-stone-700 hover:bg-stone-100"
                    }`}
                  >
                    {c.title}
                  </button>
                </li>
              ))
            )}
          </ul>
        </aside>

        {/* Main Genie Chat */}
        <section className="flex h-[640px] flex-col rounded-2xl border border-stone-200 bg-white shadow-sm lg:col-span-5">
          <div className="flex items-center justify-between border-b border-stone-100 px-4 py-3">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-orange-50 text-[#FC8019]">
                <ChefHat className="h-4 w-4" />
              </div>
              <div>
                <h1 className="text-sm font-bold text-stone-900">Twiggy Order Concierge</h1>
                <p className="text-[11px] text-stone-500">
                  {profile?.diet.toUpperCase() || "VEG"} · {profile?.preferred_city || "Bengaluru"} · Budget ₹{profile?.default_budget ?? 500}
                </p>
              </div>
            </div>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-4">
            {messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center">
                <UtensilsCrossed className="h-10 w-10 text-[#FC8019]" />
                <h2 className="mt-3 text-base font-semibold text-stone-900">
                  What would you like to eat today?
                </h2>
                <p className="mt-1 max-w-xs text-xs text-stone-500">
                  Pick a quick option below or type what you&apos;re craving.
                </p>
                <div className="mt-4 flex flex-wrap justify-center gap-2">
                  {SUGGESTED_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => sendMessage(prompt)}
                      className="rounded-full border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs font-medium text-stone-700 transition hover:border-[#FC8019] hover:bg-orange-50"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex gap-2.5 ${m.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  {m.role === "assistant" && (
                    <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-orange-100 text-[#FC8019]">
                      <ChefHat className="h-4 w-4" />
                    </div>
                  )}
                  <div
                    className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm ${
                      m.role === "user"
                        ? "bg-[#FC8019] text-white"
                        : "border border-stone-200 bg-white text-stone-800"
                    }`}
                  >
                    <p className="whitespace-pre-wrap leading-relaxed">{m.content}</p>
                    {m.tool_trace && <ToolTraceList traces={m.tool_trace} />}
                  </div>
                  {m.role === "user" && (
                    <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-stone-200 text-stone-700">
                      <UserIcon className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))
            )}

            {sending && (
              <div className="flex items-center gap-2 text-xs text-stone-500">
                <Loader2 className="h-4 w-4 animate-spin text-[#FC8019]" />
                Finding the best options for you...
              </div>
            )}
          </div>

          {listening && (
            <div className="mx-4 mb-2 flex items-center gap-2 rounded-xl bg-red-50 px-3 py-2 text-xs font-semibold text-red-700">
              <span className="h-2 w-2 animate-ping rounded-full bg-red-600" />
              Listening... Speak your order, then tap the Mic button again to send.
            </div>
          )}
          {error && (
            <div role="alert" className="mx-4 mb-2 rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="border-t border-stone-100 p-3">
            <div className="flex gap-2">
              <button
                type="button"
                onClick={toggleVoiceInput}
                aria-label="Voice input"
                title="Speak your order (English / Hinglish)"
                className={`inline-flex items-center justify-center rounded-xl border px-3 py-2.5 transition ${
                  listening
                    ? "border-red-400 bg-red-50 text-red-600"
                    : "border-stone-300 bg-white text-stone-600 hover:bg-stone-50"
                }`}
              >
                {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
              <button
                type="button"
                onClick={() => setVoiceOut(!voiceOut)}
                aria-label="Toggle voice replies"
                title="Toggle spoken replies"
                className={`inline-flex items-center justify-center rounded-xl border px-3 py-2.5 transition ${
                  voiceOut
                    ? "border-[#FC8019] bg-orange-50 text-[#FC8019]"
                    : "border-stone-300 bg-white text-stone-600 hover:bg-stone-50"
                }`}
              >
                {voiceOut ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
              </button>
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask in English or Hinglish (or tap Mic)..."
                className="flex-1 rounded-xl border border-stone-300 px-3.5 py-2.5 text-sm focus:border-[#FC8019] focus:outline-none"
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                aria-label="Send message"
                className="inline-flex items-center justify-center rounded-xl bg-[#FC8019] px-4 py-2.5 text-white shadow-sm hover:bg-[#e86c08] disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
              </button>
            </div>
          </form>
        </section>

        {/* Live Cart & Order Confirmation */}
        <aside className="space-y-4 lg:col-span-4">
          <CartPanel
            cart={cart}
            etaMins={cartEta}
            loading={cartLoading || sending}
            onUpdateQty={handleUpdateQty}
            onRemoveItem={handleRemoveItem}
            onClearCart={handleClearCart}
            onRequestPreview={() => sendMessage("Please preview my order")}
          />

          {pendingPreview && (
            <OrderPreviewCard
              preview={pendingPreview}
              address={defaultAddress}
              submitting={sending}
              onConfirmViaAgent={(highValueAck) =>
                sendMessage(
                  highValueAck
                    ? "Yes, I confirm and acknowledge the order total above ₹2,000. Place the order."
                    : "Yes, I confirm and approve placing this order."
                )
              }
            />
          )}

          {placedOrderId && (
            <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
              <p className="font-semibold">Order Placed!</p>
              <p className="mt-1 font-mono text-xs">Order ID: {placedOrderId}</p>
              <Link
                to="/orders"
                className="mt-2 inline-block text-xs font-semibold text-emerald-700 underline"
              >
                Track live order status →
              </Link>
            </div>
          )}
        </aside>
      </div>
    </main>
  );
}
