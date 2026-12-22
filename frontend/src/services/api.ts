import type {
  Address,
  AgentChatResponse,
  Cart,
  ConversationDetail,
  ConversationSummary,
  DietType,
  Order,
  RestaurantInfo,
  TokenResponse,
  UserProfile,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";
const TOKEN_STORAGE_KEY = "twiggy_genie_token";

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    let code: string | undefined;
    try {
      const body = await res.json();
      detail = body.detail || body.error || detail;
      code = body.code;
    } catch {
      // ignore non-JSON error body
    }
    throw new ApiError(detail, res.status, code);
  }

  return res.json() as Promise<T>;
}

export const api = {
  register(payload: {
    email: string;
    password: string;
    full_name: string;
    diet: DietType;
    allergens: string[];
    default_budget: number;
    preferred_city: string;
  }): Promise<TokenResponse> {
    return request<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  login(payload: { email: string; password: string }): Promise<TokenResponse> {
    return request<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getProfile(): Promise<UserProfile> {
    return request<UserProfile>("/api/profile");
  },

  updateProfile(payload: {
    full_name?: string;
    diet?: DietType;
    allergens?: string[];
    default_budget?: number;
    preferred_city?: string;
  }): Promise<UserProfile> {
    return request<UserProfile>("/api/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  addAddress(payload: {
    label: string;
    line1: string;
    city: string;
    pincode: string;
    is_default: boolean;
  }): Promise<Address> {
    return request<Address>("/api/profile/addresses", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  searchRestaurants(params: {
    city?: string;
    cuisine?: string;
    query?: string;
    max_price?: number;
    min_rating?: number;
    min_spice?: number;
    jain_friendly?: boolean;
    only_open?: boolean;
    limit?: number;
  }): Promise<RestaurantInfo[]> {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        sp.set(k, String(v));
      }
    });
    const qs = sp.toString();
    return request<RestaurantInfo[]>(`/api/restaurants${qs ? `?${qs}` : ""}`);
  },

  getMenu(restaurantId: string): Promise<import("../types/api").MenuResponse> {
    return request<import("../types/api").MenuResponse>(
      `/api/restaurants/${encodeURIComponent(restaurantId)}/menu`
    );
  },

  getRestaurant(restaurantId: string): Promise<RestaurantInfo> {
    return request<RestaurantInfo>(`/api/restaurants/${encodeURIComponent(restaurantId)}`);
  },

  getCart(): Promise<Cart> {
    return request<Cart>("/api/cart");
  },

  addToCart(dishId: string, quantity = 1): Promise<Cart> {
    return request<Cart>("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ dish_id: dishId, quantity }),
    });
  },

  updateCartItem(dishId: string, quantity: number): Promise<Cart> {
    return request<Cart>(`/api/cart/items/${encodeURIComponent(dishId)}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    });
  },

  removeCartItem(dishId: string): Promise<Cart> {
    return request<Cart>(`/api/cart/items/${encodeURIComponent(dishId)}`, {
      method: "DELETE",
    });
  },

  clearCart(): Promise<Cart> {
    return request<Cart>("/api/cart", { method: "DELETE" });
  },

  chatWithGenie(message: string, conversationId?: string | null): Promise<AgentChatResponse> {
    return request<AgentChatResponse>("/api/agent/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        conversation_id: conversationId || null,
      }),
    });
  },

  async voiceWithGenie(audioBlob: Blob, conversationId?: string | null): Promise<AgentChatResponse> {
    const token = getStoredToken();
    const form = new FormData();
    form.append("audio", audioBlob, "voice.webm");
    if (conversationId) {
      form.append("conversation_id", conversationId);
    }
    const headers = new Headers();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    const res = await fetch(`${API_BASE}/api/agent/voice`, {
      method: "POST",
      headers,
      body: form,
    });
    if (!res.ok) {
      let detail = `Voice request failed (${res.status})`;
      try {
        const body = await res.json();
        detail = body.detail || detail;
      } catch {
        // ignore
      }
      throw new ApiError(detail, res.status);
    }
    return res.json() as Promise<AgentChatResponse>;
  },

  listConversations(): Promise<ConversationSummary[]> {
    return request<ConversationSummary[]>("/api/agent/conversations");
  },

  getConversation(conversationId: string): Promise<ConversationDetail> {
    return request<ConversationDetail>(`/api/agent/conversations/${encodeURIComponent(conversationId)}`);
  },

  listOrders(): Promise<Order[]> {
    return request<Order[]>("/api/orders");
  },

  getOrder(orderId: string): Promise<Order> {
    return request<Order>(`/api/orders/${encodeURIComponent(orderId)}`);
  },

  cancelOrder(orderId: string): Promise<Order> {
    return request<Order>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: "POST",
    });
  },
};
