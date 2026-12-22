export type DietType = "veg" | "nonveg" | "jain" | "eggetarian";

export interface Address {
  id: string;
  label: string;
  line1: string;
  city: string;
  pincode: string;
  latitude: number;
  longitude: number;
  is_default: boolean;
}

export interface UserProfile {
  user_id: string;
  email: string;
  full_name: string;
  diet: DietType;
  allergens: string[];
  default_budget: number;
  preferred_city: string;
  addresses: Address[];
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  veg_type: string;
  jain_friendly: boolean;
  allergens: string[];
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Cart {
  cart_id: string;
  restaurant_id: string | null;
  restaurant_name: string | null;
  items: CartItem[];
  total_amount: number;
  item_count: number;
}

export interface ToolTraceItem {
  tool_name: string;
  arguments: Record<string, unknown>;
  ok: boolean;
  result: Record<string, unknown> | null;
  error: string | null;
  duration_ms: number;
}

export interface OrderPreview {
  confirmation_id: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartItem[];
  total_amount: number;
  delivery_eta_mins: number;
  expires_at: string;
  requires_high_value_ack: boolean;
  budget_warning: string | null;
  safety_checks: {
    diet_verified?: boolean;
    allergens_verified?: boolean;
    restaurant_open?: boolean;
  };
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: number;
}

export interface Order {
  id: string;
  restaurant_id: string;
  restaurant_name: string | null;
  status: "PLACED" | "ACCEPTED" | "PREPARING" | "OUT_FOR_DELIVERY" | "DELIVERED" | "CANCELLED";
  total_amount: number;
  delivery_eta_mins: number;
  delivery_address_snapshot: {
    label?: string;
    line1?: string;
    city?: string;
    pincode?: string;
  };
  items: OrderItem[];
  created_at: string;
  updated_at: string;
}

export interface AgentChatResponse {
  conversation_id: string;
  reply: string;
  tool_trace: ToolTraceItem[];
  iterations: number;
  pending_preview: OrderPreview | null;
  latest_order: Record<string, unknown> | null;
  degraded: boolean;
  transcript?: string | null;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessage {
  id: string;
  role: "user" | "assistant" | "tool";
  content: string;
  tool_calls: Array<{ tool_name: string; arguments: Record<string, unknown> }> | null;
  tool_results: ToolTraceItem[] | null;
  created_at: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  messages: ConversationMessage[];
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  is_available: boolean;
}

export interface RestaurantInfo {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description?: string;
  lat?: number;
  lng?: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  estimated_eta_mins: number | null;
  distance_km: number | null;
  matching_dishes?: Dish[];
}

export interface MenuResponse {
  restaurant: RestaurantInfo;
  dishes: Dish[];
}
