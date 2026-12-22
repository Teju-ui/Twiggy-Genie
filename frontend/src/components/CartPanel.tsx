import { Clock, Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
import type { Cart } from "../types/api";

interface CartPanelProps {
  cart: Cart | null;
  etaMins: number | null;
  loading: boolean;
  onUpdateQty: (dishId: string, quantity: number) => void;
  onRemoveItem: (dishId: string) => void;
  onClearCart: () => void;
  onRequestPreview: () => void;
}

export function CartPanel({
  cart,
  etaMins,
  loading,
  onUpdateQty,
  onRemoveItem,
  onClearCart,
  onRequestPreview,
}: CartPanelProps) {
  return (
    <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
      <div className="flex items-center justify-between border-b border-stone-100 pb-3">
        <div className="flex items-center gap-2">
          <ShoppingBag className="h-5 w-5 text-[#FC8019]" />
          <h2 className="text-base font-semibold text-stone-900">Live Cart</h2>
        </div>
        {cart && cart.items.length > 0 && (
          <button
            type="button"
            disabled={loading}
            onClick={onClearCart}
            className="text-xs font-medium text-stone-500 hover:text-red-600 disabled:opacity-50"
          >
            Clear
          </button>
        )}
      </div>

      {!cart || cart.items.length === 0 ? (
        <div className="py-8 text-center">
          <p className="text-sm font-medium text-stone-600">Your cart is empty</p>
          <p className="mt-1 text-xs text-stone-400">
            Ask Genie to find dishes and add them here.
          </p>
        </div>
      ) : (
        <div className="mt-3 space-y-3">
          <div className="flex items-center justify-between rounded-xl bg-orange-50/70 px-3 py-2">
            <span className="text-sm font-semibold text-stone-800">
              {cart.restaurant_name || cart.restaurant_id}
            </span>
            {etaMins !== null && (
              <span className="inline-flex items-center gap-1 text-xs font-medium text-[#c25106]">
                <Clock className="h-3.5 w-3.5" />
                {etaMins} mins
              </span>
            )}
          </div>

          <ul className="divide-y divide-stone-100">
            {cart.items.map((item) => (
              <li key={item.id} className="py-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-medium text-stone-900">{item.dish_name}</p>
                    <p className="text-xs text-stone-500">
                      ₹{item.unit_price.toFixed(0)} each · {item.veg_type}
                    </p>
                  </div>
                  <p className="text-sm font-semibold text-stone-900">
                    ₹{item.line_total.toFixed(0)}
                  </p>
                </div>

                <div className="mt-2 flex items-center justify-between">
                  <div className="inline-flex items-center rounded-lg border border-stone-200 bg-stone-50">
                    <button
                      type="button"
                      aria-label={`Decrease ${item.dish_name}`}
                      disabled={loading}
                      onClick={() => onUpdateQty(item.dish_id, item.quantity - 1)}
                      className="p-1.5 text-stone-600 hover:text-stone-900 disabled:opacity-50"
                    >
                      <Minus className="h-3.5 w-3.5" />
                    </button>
                    <span className="px-2.5 text-xs font-semibold text-stone-800">
                      {item.quantity}
                    </span>
                    <button
                      type="button"
                      aria-label={`Increase ${item.dish_name}`}
                      disabled={loading}
                      onClick={() => onUpdateQty(item.dish_id, item.quantity + 1)}
                      className="p-1.5 text-stone-600 hover:text-stone-900 disabled:opacity-50"
                    >
                      <Plus className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  <button
                    type="button"
                    aria-label={`Remove ${item.dish_name}`}
                    disabled={loading}
                    onClick={() => onRemoveItem(item.dish_id)}
                    className="rounded-lg p-1.5 text-stone-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </li>
            ))}
          </ul>

          <div className="border-t border-stone-200 pt-3">
            <div className="flex items-center justify-between text-sm font-bold text-stone-900">
              <span>Total ({cart.item_count} items)</span>
              <span>₹{cart.total_amount.toFixed(0)}</span>
            </div>

            <button
              type="button"
              disabled={loading}
              onClick={onRequestPreview}
              className="mt-3 w-full rounded-xl bg-[#FC8019] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#e86c08] disabled:opacity-50"
            >
              Ask to Preview Order
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
