import {
  Clock,
  Flame,
  Map as MapIcon,
  MapPin,
  Plus,
  Search,
  Sparkles,
  Star,
  Utensils,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CartPanel } from "../components/CartPanel";
import { RestaurantMap } from "../components/RestaurantMap";
import { useAuth } from "../hooks/useAuth";
import { api, ApiError } from "../services/api";
import type { Cart, Dish, MenuResponse, RestaurantInfo } from "../types/api";

const CITIES = ["All Cities", "Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const CUISINES = [
  "All",
  "South Indian",
  "North Indian",
  "Biryani",
  "Chinese",
  "Street Food",
  "Healthy",
  "Seafood",
  "Desserts",
];

const CUISINE_GRADIENTS: Record<string, string> = {
  "South Indian": "from-amber-500 to-orange-600",
  "North Indian": "from-rose-500 to-orange-500",
  Biryani: "from-orange-600 to-amber-700",
  Chinese: "from-red-500 to-orange-500",
  "Street Food": "from-yellow-500 to-orange-600",
  Healthy: "from-emerald-500 to-teal-600",
  Seafood: "from-sky-500 to-blue-600",
  Desserts: "from-pink-500 to-rose-500",
};

function VegBadge({ type }: { type: Dish["veg_type"] }) {
  const color =
    type === "veg"
      ? "border-emerald-600 text-emerald-600"
      : type === "egg"
      ? "border-amber-600 text-amber-600"
      : "border-red-600 text-red-600";
  const dot =
    type === "veg"
      ? "bg-emerald-600"
      : type === "egg"
      ? "bg-amber-600"
      : "bg-red-600";
  return (
    <span
      title={type}
      className={`inline-flex h-4 w-4 items-center justify-center rounded-sm border ${color}`}
    >
      <span className={`h-2 w-2 rounded-full ${dot}`} />
    </span>
  );
}

export function ExplorePage() {
  const { profile } = useAuth();
  const navigate = useNavigate();

  const [city, setCity] = useState(profile?.preferred_city || "Bengaluru");
  const [cuisine, setCuisine] = useState("All");
  const [query, setQuery] = useState("");
  const [maxPrice, setMaxPrice] = useState<string>("");
  const [minSpice, setMinSpice] = useState<string>("");
  const [jainOnly, setJainOnly] = useState(false);

  const [restaurants, setRestaurants] = useState<RestaurantInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedMenu, setSelectedMenu] = useState<MenuResponse | null>(null);
  const [menuLoading, setMenuLoading] = useState(false);
  const [showMap, setShowMap] = useState(true);

  const [cart, setCart] = useState<Cart | null>(null);
  const [cartEta, setCartEta] = useState<number | null>(null);
  const [cartBusy, setCartBusy] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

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
      // ignore
    }
  }, []);

  const loadRestaurants = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.searchRestaurants({
        city: city === "All Cities" ? undefined : city,
        cuisine: cuisine === "All" ? undefined : cuisine,
        query: query.trim() || undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        min_spice: minSpice ? Number(minSpice) : undefined,
        jain_friendly: jainOnly ? true : undefined,
        only_open: true,
        limit: 60,
      });
      setRestaurants(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load restaurants.");
    } finally {
      setLoading(false);
    }
  }, [city, cuisine, query, maxPrice, minSpice, jainOnly]);

  useEffect(() => {
    loadRestaurants();
  }, [loadRestaurants]);

  useEffect(() => {
    refreshCart();
  }, [refreshCart]);

  const openMenu = async (restaurantId: string) => {
    setMenuLoading(true);
    setError(null);
    try {
      const menu = await api.getMenu(restaurantId);
      setSelectedMenu(menu);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load menu.");
    } finally {
      setMenuLoading(false);
    }
  };

  const handleAddDish = async (dish: Dish) => {
    setCartBusy(true);
    setError(null);
    setToast(null);
    try {
      const updated = await api.addToCart(dish.id, 1);
      setCart(updated);
      if (updated.restaurant_id) {
        const rest = await api.getRestaurant(updated.restaurant_id);
        setCartEta(rest.estimated_eta_mins);
      }
      setToast(`Added ${dish.name} to cart`);
      setTimeout(() => setToast(null), 2500);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add dish to cart.");
    } finally {
      setCartBusy(false);
    }
  };

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      {/* Top Filter Banner */}
      <section className="rounded-3xl bg-gradient-to-r from-[#FC8019] to-[#ff9f43] p-6 text-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
              Discover Restaurants in {city}
            </h1>
            <p className="mt-1 text-sm text-orange-50">
              Filtered automatically for your{" "}
              <span className="font-semibold uppercase">{profile?.diet || "veg"}</span> diet
              {profile?.allergens?.length
                ? ` · Excluding ${profile.allergens.join(", ")}`
                : ""}
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate("/chat")}
            className="inline-flex items-center gap-2 rounded-2xl bg-white px-4 py-2.5 text-sm font-semibold text-[#c25106] shadow-sm transition hover:bg-orange-50"
          >
            <Sparkles className="h-4 w-4" />
            Order Concierge
          </button>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="absolute left-3.5 top-3 h-4 w-4 text-stone-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search dishes or restaurants (e.g. Dosa, Biryani)..."
              className="w-full rounded-xl bg-white py-2.5 pl-10 pr-3.5 text-sm text-stone-900 placeholder-stone-400 focus:outline-none"
            />
          </div>

          <select
            aria-label="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            className="rounded-xl bg-white px-3 py-2.5 text-sm font-medium text-stone-900 focus:outline-none"
          >
            {CITIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            aria-label="Max Price"
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            className="rounded-xl bg-white px-3 py-2.5 text-sm font-medium text-stone-900 focus:outline-none"
          >
            <option value="">Any Price</option>
            <option value="200">Under ₹200</option>
            <option value="300">Under ₹300</option>
            <option value="500">Under ₹500</option>
          </select>

          <select
            aria-label="Spice Level"
            value={minSpice}
            onChange={(e) => setMinSpice(e.target.value)}
            className="rounded-xl bg-white px-3 py-2.5 text-sm font-medium text-stone-900 focus:outline-none"
          >
            <option value="">Any Spice</option>
            <option value="3">Spicy (3+)</option>
            <option value="4">Extra Spicy (4+)</option>
          </select>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          {CUISINES.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => setCuisine(c)}
              className={`rounded-full px-3.5 py-1 text-xs font-semibold transition ${
                cuisine === c
                  ? "bg-stone-900 text-white"
                  : "bg-white/20 text-white hover:bg-white/30"
              }`}
            >
              {c}
            </button>
          ))}
          <label className="ml-auto inline-flex cursor-pointer items-center gap-1.5 rounded-full bg-white/20 px-3.5 py-1 text-xs font-semibold text-white">
            <input
              type="checkbox"
              checked={jainOnly}
              onChange={(e) => setJainOnly(e.target.checked)}
              className="accent-stone-900"
            />
            Jain Friendly
          </label>
          <button
            type="button"
            onClick={() => setShowMap(!showMap)}
            className="inline-flex items-center gap-1.5 rounded-full bg-white px-3.5 py-1 text-xs font-semibold text-[#c25106] shadow-sm hover:bg-orange-50"
          >
            <MapIcon className="h-3.5 w-3.5" />
            {showMap ? "Hide Map" : "Show Map"}
          </button>
        </div>
      </section>

      {toast && (
        <div className="mt-4 rounded-xl bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800">
          {toast}
        </div>
      )}
      {error && (
        <div role="alert" className="mt-4 rounded-xl bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        {/* Restaurant Grid */}
        <section className="lg:col-span-8">
          {loading ? (
            <div className="grid gap-4 sm:grid-cols-2">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="h-52 animate-pulse rounded-2xl bg-stone-200" />
              ))}
            </div>
          ) : restaurants.length === 0 ? (
            <div className="rounded-2xl border border-stone-200 bg-white p-10 text-center">
              <Utensils className="mx-auto h-10 w-10 text-stone-300" />
              <p className="mt-3 text-sm font-semibold text-stone-800">
                No matching foods or restaurants found
              </p>
              <p className="mt-1 text-xs text-stone-500">
                Try switching City to &ldquo;All Cities&rdquo; or relaxing your price/spice filters.
                (Your {profile?.diet || "veg"} diet &amp; allergen filters are also active.)
              </p>
            </div>
          ) : (
            <div className="space-y-6">
              {showMap && restaurants.length > 0 && (
                <RestaurantMap
                  restaurants={restaurants}
                  userLat={profile?.addresses?.[0]?.latitude}
                  userLng={profile?.addresses?.[0]?.longitude}
                  onSelectRestaurant={openMenu}
                />
              )}
              {query.trim() && (
                <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
                  <h2 className="text-base font-bold text-stone-900">
                    All Matching Foods for &ldquo;{query.trim()}&rdquo;
                  </h2>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    {restaurants
                      .flatMap((r) =>
                        (r.matching_dishes || []).map((d) => ({ dish: d, rest: r }))
                      )
                      .slice(0, 40)
                      .map(({ dish, rest }) => (
                        <div
                          key={`${rest.id}-${dish.id}`}
                          className="flex items-center justify-between gap-3 rounded-xl border border-stone-100 bg-stone-50 p-3"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <VegBadge type={dish.veg_type} />
                              <span className="truncate text-sm font-semibold text-stone-900">
                                {dish.name}
                              </span>
                            </div>
                            <p className="mt-0.5 truncate text-xs text-stone-500">
                              {rest.name} ({rest.city}) · ₹{dish.price} · {dish.prep_minutes}m
                            </p>
                          </div>
                          <button
                            type="button"
                            disabled={cartBusy}
                            onClick={() => handleAddDish(dish)}
                            className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-[#FC8019] px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#e86c08] disabled:opacity-50"
                          >
                            <Plus className="h-3.5 w-3.5" />
                            Add
                          </button>
                        </div>
                      ))}
                  </div>
                </div>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                {restaurants.map((rest) => {
                const grad =
                  CUISINE_GRADIENTS[rest.cuisine] || "from-orange-500 to-amber-600";
                return (
                  <article
                    key={rest.id}
                    className="group overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
                  >
                    <div
                      className={`relative flex h-24 items-end justify-between bg-gradient-to-r ${grad} p-4 text-white`}
                    >
                      <div>
                        <span className="rounded-full bg-black/25 px-2.5 py-0.5 text-[11px] font-semibold">
                          {rest.cuisine}
                        </span>
                        <h2 className="mt-1 text-lg font-bold leading-tight">{rest.name}</h2>
                      </div>
                      <span className="inline-flex items-center gap-1 rounded-lg bg-white px-2 py-1 text-xs font-bold text-stone-900">
                        <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                        {rest.rating.toFixed(1)}
                      </span>
                    </div>

                    <div className="p-4">
                      <div className="flex flex-wrap items-center gap-3 text-xs text-stone-500">
                        {rest.estimated_eta_mins !== null && (
                          <span className="inline-flex items-center gap-1 font-semibold text-stone-800">
                            <Clock className="h-3.5 w-3.5 text-[#FC8019]" />
                            {rest.estimated_eta_mins} mins
                          </span>
                        )}
                        {rest.distance_km !== null && (
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5" />
                            {rest.distance_km} km
                          </span>
                        )}
                        <span>{"₹".repeat(rest.price_band)}</span>
                        <span>{rest.open_hours}</span>
                        {rest.lat !== undefined && rest.lng !== undefined && (
                          <a
                            href={`https://www.openstreetmap.org/?mlat=${rest.lat}&mlon=${rest.lng}#map=16/${rest.lat}/${rest.lng}`}
                            target="_blank"
                            rel="noreferrer"
                            className="font-semibold text-[#FC8019] hover:underline"
                          >
                            Map ↗
                          </a>
                        )}
                      </div>

                      {rest.matching_dishes && rest.matching_dishes.length > 0 && (
                        <div className="mt-3 space-y-1.5 border-t border-stone-100 pt-2.5">
                          {rest.matching_dishes.slice(0, 5).map((d) => (
                            <div
                              key={d.id}
                              className="flex items-center justify-between gap-2 text-xs"
                            >
                              <span className="flex min-w-0 items-center gap-1.5 text-stone-700">
                                <VegBadge type={d.veg_type} />
                                <span className="truncate">{d.name}</span>
                              </span>
                              <div className="flex shrink-0 items-center gap-2">
                                <span className="font-semibold text-stone-900">₹{d.price}</span>
                                <button
                                  type="button"
                                  disabled={cartBusy}
                                  onClick={() => handleAddDish(d)}
                                  className="rounded-md bg-orange-50 px-2 py-0.5 text-[11px] font-semibold text-[#c25106] hover:bg-[#FC8019] hover:text-white"
                                >
                                  + Add
                                </button>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      <button
                        type="button"
                        onClick={() => openMenu(rest.id)}
                        className="mt-4 w-full rounded-xl border border-[#FC8019] py-2 text-xs font-semibold text-[#FC8019] transition hover:bg-[#FC8019] hover:text-white"
                      >
                        View Full Menu ({rest.matching_dishes?.length || 25} dishes)
                      </button>
                    </div>
                  </article>
                );
              })}
              </div>
            </div>
          )}
        </section>

        {/* Live Cart Panel */}
        <aside className="lg:col-span-4">
          <div className="sticky top-20">
            <CartPanel
              cart={cart}
              etaMins={cartEta}
              loading={cartBusy}
              onUpdateQty={async (dishId, qty) => {
                setCartBusy(true);
                try {
                  setCart(await api.updateCartItem(dishId, qty));
                } finally {
                  setCartBusy(false);
                }
              }}
              onRemoveItem={async (dishId) => {
                setCartBusy(true);
                try {
                  setCart(await api.removeCartItem(dishId));
                } finally {
                  setCartBusy(false);
                }
              }}
              onClearCart={async () => {
                setCartBusy(true);
                try {
                  setCart(await api.clearCart());
                  setCartEta(null);
                } finally {
                  setCartBusy(false);
                }
              }}
              onRequestPreview={() => navigate("/chat")}
            />
          </div>
        </aside>
      </div>

      {/* Menu Modal */}
      {(selectedMenu || menuLoading) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-hidden rounded-3xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-stone-200 px-6 py-4">
              <div>
                <h2 className="text-lg font-bold text-stone-900">
                  {selectedMenu?.restaurant.name || "Loading menu..."}
                </h2>
                {selectedMenu && (
                  <p className="text-xs text-stone-500">
                    {selectedMenu.restaurant.cuisine} · {selectedMenu.restaurant.city} ·{" "}
                    {selectedMenu.restaurant.estimated_eta_mins ?? 20} mins ETA
                  </p>
                )}
              </div>
              <button
                type="button"
                aria-label="Close menu"
                onClick={() => setSelectedMenu(null)}
                className="rounded-xl p-2 text-stone-500 hover:bg-stone-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="max-h-[68vh] overflow-y-auto p-6">
              {menuLoading ? (
                <div className="space-y-3">
                  {[1, 2, 3].map((i) => (
                    <div key={i} className="h-16 animate-pulse rounded-xl bg-stone-200" />
                  ))}
                </div>
              ) : (
                <ul className="divide-y divide-stone-100">
                  {selectedMenu?.dishes.map((dish) => (
                    <li key={dish.id} className="flex items-center justify-between gap-4 py-3.5">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <VegBadge type={dish.veg_type} />
                          <span className="font-semibold text-stone-900">{dish.name}</span>
                          {dish.jain_friendly && (
                            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                              Jain
                            </span>
                          )}
                          {dish.spice_level >= 3 && (
                            <span className="inline-flex items-center gap-0.5 text-[11px] font-medium text-orange-600">
                              <Flame className="h-3 w-3" />
                              {dish.spice_level}/5
                            </span>
                          )}
                        </div>
                        <p className="mt-1 text-xs text-stone-500">
                          ₹{dish.price} · {dish.prep_minutes}m prep · ★ {dish.rating.toFixed(1)}
                          {dish.allergens.length > 0 && ` · Allergens: ${dish.allergens.join(", ")}`}
                        </p>
                      </div>

                      <button
                        type="button"
                        disabled={cartBusy}
                        onClick={() => handleAddDish(dish)}
                        className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-[#FC8019] px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-[#e86c08] disabled:opacity-50"
                      >
                        <Plus className="h-3.5 w-3.5" />
                        Add
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
