import { AlertTriangle, CheckCircle2, Clock, MapPin, ShieldCheck } from "lucide-react";
import { useState } from "react";
import type { Address, OrderPreview } from "../types/api";

interface OrderPreviewCardProps {
  preview: OrderPreview;
  address: Address | undefined;
  submitting: boolean;
  onConfirmViaAgent: (highValueAck: boolean) => void;
}

export function OrderPreviewCard({
  preview,
  address,
  submitting,
  onConfirmViaAgent,
}: OrderPreviewCardProps) {
  const [highValueAck, setHighValueAck] = useState(false);
  const needsAck = preview.requires_high_value_ack;

  return (
    <div className="rounded-2xl border-2 border-[#FC8019]/40 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between border-b border-stone-100 pb-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-[#FC8019]" />
          <h3 className="text-base font-semibold text-stone-900">Order Confirmation Preview</h3>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-orange-50 px-2.5 py-1 text-xs font-semibold text-[#c25106]">
          <Clock className="h-3.5 w-3.5" />
          ETA {preview.delivery_eta_mins} mins
        </span>
      </div>

      <div className="mt-3 space-y-2.5 text-sm">
        <p className="font-semibold text-stone-800">{preview.restaurant_name}</p>

        {address && (
          <div className="flex items-start gap-2 rounded-xl bg-stone-50 p-2.5 text-xs text-stone-600">
            <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-stone-500" />
            <span>
              {address.label}: {address.line1}, {address.city} ({address.pincode})
            </span>
          </div>
        )}

        <ul className="space-y-1.5 rounded-xl bg-stone-50 p-3">
          {preview.items.map((item) => (
            <li key={item.dish_id} className="flex justify-between text-xs text-stone-700">
              <span>
                {item.quantity}x {item.dish_name}
              </span>
              <span className="font-medium">₹{item.line_total.toFixed(0)}</span>
            </li>
          ))}
          <li className="flex justify-between border-t border-stone-200 pt-2 text-sm font-bold text-stone-900">
            <span>Final Total</span>
            <span>₹{preview.total_amount.toFixed(0)}</span>
          </li>
        </ul>

        <div className="flex flex-wrap gap-1.5 text-[11px]">
          {preview.safety_checks?.diet_verified && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
              <CheckCircle2 className="h-3 w-3" /> Diet Verified
            </span>
          )}
          {preview.safety_checks?.allergens_verified && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
              <CheckCircle2 className="h-3 w-3" /> Allergens Verified
            </span>
          )}
          {preview.safety_checks?.restaurant_open && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
              <CheckCircle2 className="h-3 w-3" /> Restaurant Open
            </span>
          )}
        </div>

        {preview.budget_warning && (
          <div className="flex items-start gap-2 rounded-xl bg-amber-50 p-2.5 text-xs text-amber-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{preview.budget_warning}</span>
          </div>
        )}

        {needsAck && (
          <label className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50/70 p-2.5 text-xs text-amber-900">
            <input
              type="checkbox"
              checked={highValueAck}
              onChange={(e) => setHighValueAck(e.target.checked)}
              className="mt-0.5 accent-[#FC8019]"
            />
            <span>
              This order exceeds ₹2,000. I explicitly acknowledge and approve this total.
            </span>
          </label>
        )}

        <button
          type="button"
          disabled={submitting || (needsAck && !highValueAck)}
          onClick={() => onConfirmViaAgent(highValueAck)}
          className="w-full rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {submitting ? "Confirming with Genie..." : "Confirm & Place Order"}
        </button>
      </div>
    </div>
  );
}
