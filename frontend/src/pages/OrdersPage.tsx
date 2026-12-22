import { CheckCircle2, Clock, Package, RefreshCw, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../services/api";
import type { Order } from "../types/api";

const STEPS: Order["status"][] = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];

export function OrdersPage() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOrders = useCallback(async () => {
    try {
      const list = await api.listOrders();
      setOrders(list);
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load orders.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOrders();
    const interval = setInterval(loadOrders, 8000);
    return () => clearInterval(interval);
  }, [loadOrders]);

  const handleCancel = async (orderId: string) => {
    try {
      await api.cancelOrder(orderId);
      await loadOrders();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel order.");
    }
  };

  return (
    <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-stone-900">Order Tracking</h1>
          <p className="mt-1 text-sm text-stone-500">
            Live status updates automatically every 8 seconds.
          </p>
        </div>
        <button
          type="button"
          onClick={loadOrders}
          className="inline-flex items-center gap-1.5 rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && (
        <div role="alert" className="mt-4 rounded-xl bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="mt-6 space-y-4">
          <div className="h-40 animate-pulse rounded-2xl bg-stone-200" />
          <div className="h-40 animate-pulse rounded-2xl bg-stone-200" />
        </div>
      ) : orders.length === 0 ? (
        <div className="mt-8 rounded-2xl border border-stone-200 bg-white p-10 text-center">
          <Package className="mx-auto h-10 w-10 text-stone-300" />
          <p className="mt-3 text-sm font-semibold text-stone-700">No orders yet</p>
          <p className="mt-1 text-xs text-stone-500">
            Place an order through Genie Chat to track it here.
          </p>
        </div>
      ) : (
        <div className="mt-6 space-y-5">
          {orders.map((order) => {
            const currentIdx = STEPS.indexOf(order.status);
            const isCancelled = order.status === "CANCELLED";
            const canCancel = order.status === "PLACED" || order.status === "ACCEPTED";

            return (
              <article
                key={order.id}
                className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-stone-100 pb-3">
                  <div>
                    <h2 className="text-base font-bold text-stone-900">
                      {order.restaurant_name || order.restaurant_id}
                    </h2>
                    <p className="font-mono text-xs text-stone-500">Order ID: {order.id}</p>
                  </div>

                  <div className="flex items-center gap-2">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${
                        isCancelled
                          ? "bg-red-50 text-red-700"
                          : order.status === "DELIVERED"
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-orange-50 text-[#c25106]"
                      }`}
                    >
                      {isCancelled ? (
                        <XCircle className="h-3.5 w-3.5" />
                      ) : (
                        <CheckCircle2 className="h-3.5 w-3.5" />
                      )}
                      {order.status}
                    </span>

                    {canCancel && (
                      <button
                        type="button"
                        onClick={() => handleCancel(order.id)}
                        className="rounded-xl border border-red-200 px-3 py-1 text-xs font-semibold text-red-600 hover:bg-red-50"
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </div>

                {!isCancelled && (
                  <div className="mt-4 grid grid-cols-5 gap-2">
                    {STEPS.map((step, idx) => {
                      const done = currentIdx >= idx;
                      return (
                        <div key={step} className="text-center">
                          <div
                            className={`h-2 rounded-full ${
                              done ? "bg-[#FC8019]" : "bg-stone-200"
                            }`}
                          />
                          <p
                            className={`mt-1.5 text-[10px] font-semibold ${
                              done ? "text-stone-900" : "text-stone-400"
                            }`}
                          >
                            {step.replace(/_/g, " ")}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                )}

                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-stone-50 p-3 text-xs">
                  <div className="space-y-1">
                    {order.items.map((item) => (
                      <p key={item.dish_id} className="text-stone-700">
                        {item.quantity}x {item.dish_name} (₹{item.unit_price.toFixed(0)})
                      </p>
                    ))}
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-stone-900">
                      ₹{order.total_amount.toFixed(0)}
                    </p>
                    <p className="mt-0.5 inline-flex items-center gap-1 text-stone-500">
                      <Clock className="h-3.5 w-3.5" />
                      ETA {order.delivery_eta_mins} mins
                    </p>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </main>
  );
}
