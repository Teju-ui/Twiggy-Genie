"""Reproducible dataset importer for Twiggy Genie (v1).

Validates and imports restaurants.json and dishes.json into the configured database.
Preserves exact dataset IDs (R001..R120, D0001..D3000) as required by the specification.
"""

import json
import sys
from pathlib import Path

from sqlalchemy import func, select

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.base import Base, SessionLocal, engine  # noqa: E402
from app.models.catalog import Dish, Restaurant  # noqa: E402

DATASET_DIR = ROOT_DIR / "dataset" / "twiggy_genie_v1"
VALID_VEG_TYPES = {"veg", "egg", "nonveg"}


def validate_restaurant(raw: dict) -> dict:
    rid = str(raw["id"]).strip()
    if not rid.startswith("R"):
        raise ValueError(f"Invalid restaurant id: {rid}")
    rating = float(raw["rating"])
    if not (0.0 <= rating <= 5.0):
        raise ValueError(f"Invalid restaurant rating for {rid}: {rating}")
    price_band = int(raw["price_band"])
    if not (1 <= price_band <= 4):
        raise ValueError(f"Invalid price_band for {rid}: {price_band}")
    return {
        "id": rid,
        "name": str(raw["name"]).strip(),
        "city": str(raw["city"]).strip(),
        "cuisine": str(raw["cuisine"]).strip(),
        "description": str(raw.get("description") or ""),
        "lat": float(raw["lat"]),
        "lng": float(raw["lng"]),
        "rating": rating,
        "open_hours": str(raw["open_hours"]).strip(),
        "is_open": bool(raw["is_open"]),
        "price_band": price_band,
    }


def validate_dish(raw: dict, valid_restaurant_ids: set[str]) -> dict:
    did = str(raw["id"]).strip()
    if not did.startswith("D"):
        raise ValueError(f"Invalid dish id: {did}")
    rid = str(raw["restaurant_id"]).strip()
    if rid not in valid_restaurant_ids:
        raise ValueError(f"Dish {did} references unknown restaurant_id {rid}")
    veg_type = str(raw["veg_type"]).strip().lower()
    if veg_type not in VALID_VEG_TYPES:
        raise ValueError(f"Dish {did} has invalid veg_type: {veg_type}")
    spice_level = int(raw["spice_level"])
    if not (0 <= spice_level <= 5):
        raise ValueError(f"Dish {did} has invalid spice_level: {spice_level}")
    price = float(raw["price"])
    if price <= 0:
        raise ValueError(f"Dish {did} has non-positive price: {price}")
    prep_minutes = int(raw["prep_minutes"])
    if prep_minutes <= 0:
        raise ValueError(f"Dish {did} has non-positive prep_minutes: {prep_minutes}")
    rating = float(raw["rating"])
    if not (0.0 <= rating <= 5.0):
        raise ValueError(f"Dish {did} has invalid rating: {rating}")
    allergens = [str(a).strip().lower() for a in (raw.get("allergens") or [])]

    return {
        "id": did,
        "restaurant_id": rid,
        "name": str(raw["name"]).strip(),
        "veg_type": veg_type,
        "jain_friendly": bool(raw["jain_friendly"]),
        "spice_level": spice_level,
        "allergens": allergens,
        "price": price,
        "prep_minutes": prep_minutes,
        "rating": rating,
        "is_available": True,
    }


def import_dataset(dataset_dir: Path = DATASET_DIR, force: bool = False) -> tuple[int, int]:
    restaurants_path = dataset_dir / "restaurants.json"
    dishes_path = dataset_dir / "dishes.json"

    if not restaurants_path.exists() or not dishes_path.exists():
        raise FileNotFoundError(f"Dataset files not found in {dataset_dir}")

    with open(restaurants_path, "r", encoding="utf-8") as f:
        raw_restaurants = json.load(f)
    with open(dishes_path, "r", encoding="utf-8") as f:
        raw_dishes = json.load(f)

    Base.metadata.create_all(bind=engine)

    if not force:
        with SessionLocal() as session:
            existing_r = int(session.scalar(select(func.count()).select_from(Restaurant)) or 0)
            existing_d = int(session.scalar(select(func.count()).select_from(Dish)) or 0)
            if existing_r == len(raw_restaurants) and existing_d == len(raw_dishes):
                return existing_r, existing_d

    validated_restaurants = [validate_restaurant(r) for r in raw_restaurants]
    valid_restaurant_ids = {r["id"] for r in validated_restaurants}
    validated_dishes = [validate_dish(d, valid_restaurant_ids) for d in raw_dishes]

    with SessionLocal() as session:
        for r_data in validated_restaurants:
            session.merge(Restaurant(**r_data))
        for d_data in validated_dishes:
            session.merge(Dish(**d_data))
        session.commit()

        rest_count = session.scalar(select(func.count()).select_from(Restaurant))
        dish_count = session.scalar(select(func.count()).select_from(Dish))

    return int(rest_count or 0), int(dish_count or 0)


if __name__ == "__main__":
    r_count, d_count = import_dataset()
    print(f"Imported and verified: {r_count} restaurants, {d_count} dishes.")
