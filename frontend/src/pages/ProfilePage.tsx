import { MapPin, Plus, Save } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useAuth } from "../hooks/useAuth";
import { api, ApiError } from "../services/api";
import type { DietType } from "../types/api";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];

export function ProfilePage() {
  const { profile, refreshProfile } = useAuth();
  const [fullName, setFullName] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [diet, setDiet] = useState<DietType>("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState("500");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [addrLabel, setAddrLabel] = useState("Home");
  const [addrLine1, setAddrLine1] = useState("");
  const [addrCity, setAddrCity] = useState("Bengaluru");
  const [addrPincode, setAddrPincode] = useState("560001");
  const [addingAddr, setAddingAddr] = useState(false);

  useEffect(() => {
    if (profile) {
      setFullName(profile.full_name);
      setCity(profile.preferred_city);
      setDiet(profile.diet);
      setAllergens(profile.allergens);
      setBudget(String(profile.default_budget));
      setAddrCity(profile.preferred_city);
    }
  }, [profile]);

  const toggleAllergen = (item: string) => {
    setAllergens((prev) =>
      prev.includes(item) ? prev.filter((a) => a !== item) : [...prev, item]
    );
  };

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSaving(true);
    try {
      await api.updateProfile({
        full_name: fullName.trim(),
        preferred_city: city,
        diet,
        allergens,
        default_budget: Number(budget),
      });
      await refreshProfile();
      setMessage("Profile saved successfully.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  };

  const handleAddAddress = async (e: FormEvent) => {
    e.preventDefault();
    if (!addrLine1.trim()) return;
    setAddingAddr(true);
    setError(null);
    try {
      await api.addAddress({
        label: addrLabel.trim() || "Home",
        line1: addrLine1.trim(),
        city: addrCity,
        pincode: addrPincode.trim() || "560001",
        is_default: true,
      });
      setAddrLine1("");
      await refreshProfile();
      setMessage("Delivery address added and set as default.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add address.");
    } finally {
      setAddingAddr(false);
    }
  };

  if (!profile) {
    return (
      <div className="mx-auto max-w-4xl p-6">
        <div className="h-64 animate-pulse rounded-2xl bg-stone-200" />
      </div>
    );
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <h1 className="text-2xl font-bold text-stone-900">Your Profile &amp; Guardrails</h1>
      <p className="mt-1 text-sm text-stone-500">
        Genie enforces these dietary, allergen, and budget rules on the backend.
      </p>

      {message && (
        <div className="mt-4 rounded-xl bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {message}
        </div>
      )}
      {error && (
        <div className="mt-4 rounded-xl bg-red-50 px-4 py-2.5 text-sm text-red-700">{error}</div>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <form
          onSubmit={handleSaveProfile}
          className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm"
        >
          <h2 className="text-base font-semibold text-stone-900">Dietary &amp; Budget</h2>

          <div className="mt-4 space-y-4">
            <div>
              <label htmlFor="prof-name" className="block text-xs font-semibold text-stone-700">
                Full Name
              </label>
              <input
                id="prof-name"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-[#FC8019] focus:outline-none"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="prof-city" className="block text-xs font-semibold text-stone-700">
                  City
                </label>
                <select
                  id="prof-city"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm focus:border-[#FC8019] focus:outline-none"
                >
                  {CITIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="prof-diet" className="block text-xs font-semibold text-stone-700">
                  Dietary Preference
                </label>
                <select
                  id="prof-diet"
                  value={diet}
                  onChange={(e) => setDiet(e.target.value as DietType)}
                  className="mt-1 w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm focus:border-[#FC8019] focus:outline-none"
                >
                  <option value="veg">veg</option>
                  <option value="jain">jain</option>
                  <option value="eggetarian">eggetarian</option>
                  <option value="nonveg">nonveg</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="prof-budget" className="block text-xs font-semibold text-stone-700">
                Default Budget (₹)
              </label>
              <input
                id="prof-budget"
                type="number"
                min={50}
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-[#FC8019] focus:outline-none"
              />
            </div>

            <div>
              <span className="block text-xs font-semibold text-stone-700">Allergens</span>
              <div className="mt-2 flex flex-wrap gap-2">
                {ALLERGENS.map((item) => {
                  const active = allergens.includes(item);
                  return (
                    <button
                      key={item}
                      type="button"
                      onClick={() => toggleAllergen(item)}
                      className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                        active
                          ? "bg-[#FC8019] text-white"
                          : "border border-stone-300 bg-stone-50 text-stone-700 hover:bg-stone-100"
                      }`}
                    >
                      {item.replace("_", " ")}
                    </button>
                  );
                })}
              </div>
            </div>

            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-xl bg-[#FC8019] px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#e86c08] disabled:opacity-50"
            >
              <Save className="h-4 w-4" />
              {saving ? "Saving..." : "Save Profile"}
            </button>
          </div>
        </form>

        <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-semibold text-stone-900">Delivery Addresses</h2>

          <ul className="mt-4 space-y-2.5">
            {profile.addresses.map((addr) => (
              <li
                key={addr.id}
                className="flex items-start gap-2.5 rounded-xl border border-stone-200 bg-stone-50 p-3 text-sm"
              >
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-[#FC8019]" />
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-stone-900">{addr.label}</span>
                    {addr.is_default && (
                      <span className="rounded-full bg-orange-100 px-2 py-0.5 text-[10px] font-semibold text-[#c25106]">
                        Default
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-stone-600">
                    {addr.line1}, {addr.city} - {addr.pincode}
                  </p>
                </div>
              </li>
            ))}
          </ul>

          <form onSubmit={handleAddAddress} className="mt-5 space-y-3 border-t border-stone-100 pt-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-stone-500">
              Add New Default Address
            </h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                type="text"
                placeholder="Label (Home / Work)"
                value={addrLabel}
                onChange={(e) => setAddrLabel(e.target.value)}
                className="rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-[#FC8019] focus:outline-none"
              />
              <input
                type="text"
                placeholder="Pincode"
                value={addrPincode}
                onChange={(e) => setAddrPincode(e.target.value)}
                className="rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-[#FC8019] focus:outline-none"
              />
            </div>
            <input
              type="text"
              required
              placeholder="Street address / Landmark"
              value={addrLine1}
              onChange={(e) => setAddrLine1(e.target.value)}
              className="w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-[#FC8019] focus:outline-none"
            />
            <select
              value={addrCity}
              onChange={(e) => setAddrCity(e.target.value)}
              className="w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm focus:border-[#FC8019] focus:outline-none"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <button
              type="submit"
              disabled={addingAddr}
              className="inline-flex items-center gap-1.5 rounded-xl border border-stone-300 bg-white px-4 py-2 text-sm font-semibold text-stone-800 hover:bg-stone-50 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              {addingAddr ? "Adding..." : "Add Address"}
            </button>
          </form>
        </div>
      </div>
    </main>
  );
}
