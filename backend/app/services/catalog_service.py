from difflib import SequenceMatcher
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import normalize_allergens
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.schemas.commerce import DishResponse, MenuResponse, RestaurantResponse
from app.services.eta import calculate_delivery_eta, resolve_user_location
from app.services.guardrails import check_dish_allergens, check_dish_diet

QUERY_ALIASES: dict[str, str] = {
    "biriyani": "biryani",
    "briyani": "biryani",
    "biriani": "biryani",
    "dosai": "dosa",
    "idly": "idli",
    "wada": "vada",
    "panir": "paneer",
    "paner": "paneer",
    "parotta": "paratha",
    "porotta": "paratha",
    "chappati": "chapati",
    "chapathi": "chapati",
    "momos": "momo",
    "tandori": "tandoori",
    "pulao": "pulav",
    "pulav": "pulao",
}


def _matches_query(q_lower: str, dish_name: str, rest_name: str, rest_cuisine: str) -> bool:
    haystack = f"{dish_name} {rest_name} {rest_cuisine}".lower()
    if q_lower in haystack:
        return True
    normalized_tokens = [QUERY_ALIASES.get(tok, tok) for tok in q_lower.split()]
    norm_query = " ".join(normalized_tokens)
    if norm_query in haystack:
        return True
    haystack_words = haystack.replace("-", " ").split()
    for q_tok in normalized_tokens:
        if len(q_tok) < 3:
            if q_tok not in haystack:
                return False
            continue
        if q_tok in haystack:
            continue
        if not any(SequenceMatcher(None, q_tok, hw).ratio() >= 0.78 for hw in haystack_words):
            return False
    return True


def search_restaurants(
    db: Session,
    user: User | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    veg_type: str | None = None,
    diet: str | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    jain_friendly: bool | None = None,
    exclude_allergens: list[str] | None = None,
    max_eta_mins: int | None = None,
    only_open: bool = True,
    limit: int = 20,
) -> list[RestaurantResponse]:
    stmt = select(Restaurant)
    if city:
        stmt = stmt.where(Restaurant.city.ilike(city.strip()))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if only_open:
        stmt = stmt.where(Restaurant.is_open.is_(True))

    restaurants = db.scalars(stmt.order_by(Restaurant.rating.desc())).all()

    effective_diet = diet or (user.profile.diet if user and user.profile else None)
    user_allergens = normalize_allergens(
        exclude_allergens if exclude_allergens is not None else (user.profile.allergens if user and user.profile else [])
    )

    user_lat, user_lng = (None, None)
    if user:
        user_lat, user_lng, _ = resolve_user_location(db, user)

    results: list[RestaurantResponse] = []
    q_lower = query.strip().lower() if query else None

    for rest in restaurants:
        rest_dishes = db.scalars(
            select(Dish).where(Dish.restaurant_id == rest.id, Dish.is_available.is_(True))
        ).all()

        matching: list[Dish] = []
        for d in rest_dishes:
            if veg_type and d.veg_type != veg_type.strip().lower():
                continue
            if effective_diet and check_dish_diet(d, effective_diet) is not None:
                continue
            if user_allergens and check_dish_allergens(d, user_allergens) is not None:
                continue
            if max_price is not None and float(d.price) > max_price:
                continue
            if min_spice is not None and d.spice_level < min_spice:
                continue
            if max_spice is not None and d.spice_level > max_spice:
                continue
            if jain_friendly is True and not d.jain_friendly:
                continue
            if q_lower and not _matches_query(q_lower, d.name, rest.name, rest.cuisine):
                continue

            if max_eta_mins is not None and user_lat is not None and user_lng is not None:
                dish_eta, _ = calculate_delivery_eta(d.prep_minutes, user_lat, user_lng, rest.lat, rest.lng)
                if dish_eta > max_eta_mins:
                    continue

            matching.append(d)

        if not matching:
            continue

        avg_prep = min(d.prep_minutes for d in matching)
        est_eta, dist_km = (
            calculate_delivery_eta(avg_prep, user_lat, user_lng, rest.lat, rest.lng)
            if user_lat is not None and user_lng is not None
            else (None, None)
        )

        results.append(
            RestaurantResponse(
                id=rest.id,
                name=rest.name,
                city=rest.city,
                cuisine=rest.cuisine,
                description=rest.description,
                lat=rest.lat,
                lng=rest.lng,
                rating=rest.rating,
                open_hours=rest.open_hours,
                is_open=rest.is_open,
                price_band=rest.price_band,
                estimated_eta_mins=est_eta,
                distance_km=dist_km,
                matching_dishes=[DishResponse.model_validate(d) for d in matching[:10]],
            )
        )
        if len(results) >= limit:
            break

    return results


def get_menu(
    db: Session,
    restaurant_id: str,
    user: User | None = None,
    veg_type: str | None = None,
    max_price: float | None = None,
    jain_friendly: bool | None = None,
    min_spice: int | None = None,
) -> MenuResponse | None:
    rest = db.get(Restaurant, restaurant_id)
    if not rest:
        return None

    stmt = select(Dish).where(Dish.restaurant_id == rest.id)
    if veg_type:
        stmt = stmt.where(Dish.veg_type == veg_type.strip().lower())
    if max_price is not None:
        stmt = stmt.where(Dish.price <= max_price)
    if jain_friendly is True:
        stmt = stmt.where(Dish.jain_friendly.is_(True))
    if min_spice is not None:
        stmt = stmt.where(Dish.spice_level >= min_spice)

    dishes = db.scalars(stmt.order_by(Dish.rating.desc())).all()

    est_eta, dist_km = (None, None)
    if user and dishes:
        u_lat, u_lng, _ = resolve_user_location(db, user)
        min_prep = min(d.prep_minutes for d in dishes)
        est_eta, dist_km = calculate_delivery_eta(min_prep, u_lat, u_lng, rest.lat, rest.lng)

    return MenuResponse(
        restaurant=RestaurantResponse(
            id=rest.id,
            name=rest.name,
            city=rest.city,
            cuisine=rest.cuisine,
            description=rest.description,
            lat=rest.lat,
            lng=rest.lng,
            rating=rest.rating,
            open_hours=rest.open_hours,
            is_open=rest.is_open,
            price_band=rest.price_band,
            estimated_eta_mins=est_eta,
            distance_km=dist_km,
        ),
        dishes=[DishResponse.model_validate(d) for d in dishes],
    )
