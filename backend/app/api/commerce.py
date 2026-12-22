from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user
from app.database.base import get_db
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.schemas.commerce import (
    CartItemAddRequest,
    CartItemUpdateRequest,
    CartResponse,
    DishResponse,
    MenuResponse,
    OrderPreviewResponse,
    OrderResponse,
    PlaceOrderRequest,
    RestaurantResponse,
)
from app.services import cart_service, catalog_service, order_service
from app.services.eta import calculate_delivery_eta, resolve_user_location

router = APIRouter(prefix="/api", tags=["commerce"])


@router.get("/restaurants", response_model=list[RestaurantResponse])
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    veg_type: str | None = None,
    max_price: float | None = Query(default=None, gt=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    jain_friendly: bool | None = None,
    exclude_allergens: list[str] | None = Query(default=None),
    max_eta_mins: int | None = Query(default=None, gt=0),
    only_open: bool = True,
    limit: int = Query(default=20, ge=1, le=120),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[RestaurantResponse]:
    return catalog_service.search_restaurants(
        db=db,
        user=current_user,
        city=city,
        cuisine=cuisine,
        query=query,
        veg_type=veg_type,
        max_price=max_price,
        min_rating=min_rating,
        min_spice=min_spice,
        max_spice=max_spice,
        jain_friendly=jain_friendly,
        exclude_allergens=exclude_allergens,
        max_eta_mins=max_eta_mins,
        only_open=only_open,
        limit=limit,
    )


@router.get("/restaurants/{restaurant_id}", response_model=RestaurantResponse)
def get_restaurant(
    restaurant_id: str,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> RestaurantResponse:
    rest = db.get(Restaurant, restaurant_id)
    if not rest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")
    est_eta, dist_km = (None, None)
    if current_user:
        u_lat, u_lng, _ = resolve_user_location(db, current_user)
        est_eta, dist_km = calculate_delivery_eta(15, u_lat, u_lng, rest.lat, rest.lng)
    return RestaurantResponse(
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
    )


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuResponse)
def get_menu(
    restaurant_id: str,
    veg_type: str | None = None,
    max_price: float | None = Query(default=None, gt=0),
    jain_friendly: bool | None = None,
    min_spice: int | None = Query(default=None, ge=0, le=5),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> MenuResponse:
    menu = catalog_service.get_menu(
        db=db,
        restaurant_id=restaurant_id,
        user=current_user,
        veg_type=veg_type,
        max_price=max_price,
        jain_friendly=jain_friendly,
        min_spice=min_spice,
    )
    if not menu:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found.")
    return menu


@router.get("/dishes/search", response_model=list[DishResponse])
def search_dishes(
    query: str | None = None,
    city: str | None = None,
    veg_type: str | None = None,
    max_price: float | None = Query(default=None, gt=0),
    jain_friendly: bool | None = None,
    min_spice: int | None = Query(default=None, ge=0, le=5),
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> list[DishResponse]:
    stmt = select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id)
    if city:
        stmt = stmt.where(Restaurant.city.ilike(city.strip()))
    if veg_type:
        stmt = stmt.where(Dish.veg_type == veg_type.strip().lower())
    if max_price is not None:
        stmt = stmt.where(Dish.price <= max_price)
    if jain_friendly is True:
        stmt = stmt.where(Dish.jain_friendly.is_(True))
    if min_spice is not None:
        stmt = stmt.where(Dish.spice_level >= min_spice)
    if query:
        stmt = stmt.where(Dish.name.ilike(f"%{query.strip()}%"))

    dishes = db.scalars(stmt.order_by(Dish.rating.desc()).limit(limit)).all()
    return [DishResponse.model_validate(d) for d in dishes]


@router.get("/cart", response_model=CartResponse)
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    cart = cart_service.get_or_create_cart(db, current_user)
    return cart_service.serialize_cart(db, cart)


@router.post("/cart/items", response_model=CartResponse)
def add_to_cart(
    req: CartItemAddRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return cart_service.add_to_cart(db, current_user, req.dish_id, req.quantity)


@router.patch("/cart/items/{dish_id}", response_model=CartResponse)
def update_cart_item(
    dish_id: str,
    req: CartItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return cart_service.update_cart_item(db, current_user, dish_id, req.quantity)


@router.delete("/cart/items/{dish_id}", response_model=CartResponse)
def remove_cart_item(
    dish_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return cart_service.remove_cart_item(db, current_user, dish_id)


@router.delete("/cart", response_model=CartResponse)
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartResponse:
    return cart_service.clear_cart(db, current_user)


@router.post("/orders/preview", response_model=OrderPreviewResponse)
def preview_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewResponse:
    return order_service.preview_order(db, current_user)


@router.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def place_order(
    req: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return order_service.place_order(
        db=db,
        user=current_user,
        confirmation_id=req.confirmation_id,
        high_value_acknowledged=req.high_value_acknowledged,
    )


@router.get("/orders", response_model=list[OrderResponse])
def list_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrderResponse]:
    return order_service.list_orders(db, current_user)


@router.get("/orders/{order_id}", response_model=OrderResponse)
def track_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return order_service.track_order(db, current_user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
def cancel_order(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderResponse:
    return order_service.cancel_order(db, current_user, order_id)


@router.post("/orders/simulate")
def simulate_orders(
    min_age_seconds: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    advanced = order_service.advance_simulated_orders(db, min_age_seconds=min_age_seconds)
    return {"advanced_count": advanced}
