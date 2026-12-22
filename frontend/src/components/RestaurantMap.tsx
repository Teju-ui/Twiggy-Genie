import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";
import type { RestaurantInfo } from "../types/api";

interface RestaurantMapProps {
  restaurants: RestaurantInfo[];
  userLat?: number;
  userLng?: number;
  onSelectRestaurant: (restaurantId: string) => void;
}

export function RestaurantMap({
  restaurants,
  userLat,
  userLng,
  onSelectRestaurant,
}: RestaurantMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    if (!mapRef.current) {
      const centerLat = userLat ?? restaurants[0]?.lat ?? 12.9716;
      const centerLng = userLng ?? restaurants[0]?.lng ?? 77.5946;
      mapRef.current = L.map(containerRef.current).setView([centerLat, centerLng], 12);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(mapRef.current);
    }

    const map = mapRef.current;
    // Clear existing layers except tile layer
    map.eachLayer((layer) => {
      if (!(layer instanceof L.TileLayer)) {
        map.removeLayer(layer);
      }
    });

    const bounds: L.LatLngExpression[] = [];

    if (userLat !== undefined && userLng !== undefined) {
      bounds.push([userLat, userLng]);
      L.circleMarker([userLat, userLng], {
        radius: 8,
        color: "#1d4ed8",
        fillColor: "#3b82f6",
        fillOpacity: 0.9,
        weight: 2,
      })
        .bindPopup("<strong>Your Delivery Location</strong>")
        .addTo(map);
    }

    restaurants.forEach((r) => {
      if (typeof r.lat !== "number" || typeof r.lng !== "number") return;
      bounds.push([r.lat, r.lng]);

      const marker = L.circleMarker([r.lat, r.lng], {
        radius: 8,
        color: "#c25106",
        fillColor: "#FC8019",
        fillOpacity: 0.9,
        weight: 2,
      }).addTo(map);

      const popupDiv = document.createElement("div");
      popupDiv.className = "text-xs space-y-1";
      popupDiv.innerHTML = `
        <div style="font-weight:700;font-size:13px;">${r.name}</div>
        <div style="color:#57534e;">${r.cuisine} · ★ ${r.rating.toFixed(1)}${
          r.estimated_eta_mins ? ` · ${r.estimated_eta_mins} mins` : ""
        }</div>
      `;
      const btn = document.createElement("button");
      btn.textContent = "View Menu";
      btn.style.cssText =
        "margin-top:6px;background:#FC8019;color:#fff;border:none;border-radius:6px;padding:4px 10px;font-weight:600;cursor:pointer;";
      btn.onclick = () => onSelectRestaurant(r.id);
      popupDiv.appendChild(btn);

      marker.bindPopup(popupDiv);
    });

    if (bounds.length > 0) {
      map.fitBounds(L.latLngBounds(bounds), { padding: [30, 30], maxZoom: 13 });
    }
  }, [restaurants, userLat, userLng, onSelectRestaurant]);

  useEffect(() => {
    return () => {
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  return (
    <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
      <div ref={containerRef} className="h-72 w-full z-0" />
    </div>
  );
}
