import { ArrowRight, CheckCircle2, Clock, ShieldCheck, Star, Utensils, UtensilsCrossed } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { api } from "../services/api";
import type { RestaurantInfo } from "../types/api";

export function LandingPage() {
  const { token } = useAuth();
  const [featured, setFeatured] = useState<RestaurantInfo[]>([]);

  useEffect(() => {
    api
      .searchRestaurants({ city: "Bengaluru", only_open: true, limit: 4 })
      .then(setFeatured)
      .catch(() => setFeatured([]));
  }, []);

  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:py-16">
      <div className="grid items-center gap-10 lg:grid-cols-2">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-orange-100 px-3.5 py-1 text-xs font-semibold text-[#c25106]">
            <UtensilsCrossed className="h-3.5 w-3.5" />
            Fresh Kitchens · Fast Delivery
          </span>

          <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-stone-900 sm:text-5xl">
            Order food naturally with{" "}
            <span className="text-[#FC8019]">Twiggy Genie</span>
          </h1>

          <p className="mt-4 text-base leading-relaxed text-stone-600 sm:text-lg">
            Browse 120 local restaurants across 6 cities or simply type what you&apos;re craving—with
            your dietary preferences, allergies, budget, and delivery time respected automatically.
          </p>

          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              to={token ? "/explore" : "/register"}
              className="inline-flex items-center gap-2 rounded-2xl bg-[#FC8019] px-6 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#e86c08]"
            >
              {token ? "Explore Restaurants" : "Get Started"}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to={token ? "/chat" : "/login"}
              className="inline-flex items-center rounded-2xl border border-stone-300 bg-white px-6 py-3.5 text-sm font-semibold text-stone-800 transition hover:bg-stone-50"
            >
              {token ? "Order Chat" : "Sign In"}
            </Link>
          </div>
        </div>

        <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
          <div className="rounded-2xl bg-gradient-to-r from-orange-50 to-amber-50 p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-[#c25106]">
              Quick Order Example
            </p>
            <p className="mt-1.5 text-sm font-medium text-stone-800">
              &ldquo;Order something spicy under ₹300, vegetarian, no peanuts, and delivered within
              30 minutes.&rdquo;
            </p>
          </div>

          <div className="mt-5 space-y-3.5">
            <div className="flex items-start gap-3">
              <div className="rounded-xl bg-orange-50 p-2 text-[#FC8019]">
                <Utensils className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-stone-900">
                  120 Restaurants &amp; 3,000 Dishes
                </h3>
                <p className="text-xs text-stone-500">
                  Live menus across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai &amp; Pune.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <div className="rounded-xl bg-emerald-50 p-2 text-emerald-600">
                <ShieldCheck className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-stone-900">
                  Diet &amp; Allergy Protection
                </h3>
                <p className="text-xs text-stone-500">
                  Every dish is checked against Veg, Jain, Eggetarian, and allergen settings.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <div className="rounded-xl bg-amber-50 p-2 text-amber-600">
                <CheckCircle2 className="h-4 w-4" />
              </div>
              <div>
                <h3 className="text-sm font-semibold text-stone-900">
                  Review Before You Order
                </h3>
                <p className="text-xs text-stone-500">
                  See your full dish list, total price, and delivery ETA before confirming.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {featured.length > 0 && (
        <section className="mt-14">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-bold text-stone-900">Popular in Bengaluru</h2>
            <Link
              to={token ? "/explore" : "/register"}
              className="text-sm font-semibold text-[#FC8019] hover:underline"
            >
              View all →
            </Link>
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {featured.map((r) => (
              <div
                key={r.id}
                className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-orange-50 px-2.5 py-0.5 text-[11px] font-semibold text-[#c25106]">
                    {r.cuisine}
                  </span>
                  <span className="inline-flex items-center gap-1 text-xs font-bold text-stone-800">
                    <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                    {r.rating.toFixed(1)}
                  </span>
                </div>
                <h3 className="mt-2.5 text-base font-bold text-stone-900">{r.name}</h3>
                <p className="mt-1 flex items-center gap-1 text-xs text-stone-500">
                  <Clock className="h-3.5 w-3.5 text-[#FC8019]" />
                  {r.open_hours} · {"₹".repeat(r.price_band)}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}
