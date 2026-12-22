import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.constants import CANCELLABLE_STATUSES, ORDER_STATUS_FLOW
from app.models.catalog import Dish, Restaurant
from app.models.commerce import CartItem, Order, OrderConfirmation, OrderItem
from app.models.user import User
from app.schemas.commerce import OrderItemResponse, OrderPreviewResponse, OrderResponse
from app.services.cart_service import get_or_create_cart, invalidate_pending_confirmations, serialize_cart
from app.services.eta import calculate_delivery_eta, resolve_user_location
from app.services.guardrails import GuardrailError, validate_dish_for_user


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_cart_hash(restaurant_id: str, items: list[dict]) -> str:
    canonical = {
        "restaurant_id": restaurant_id,
        "items": sorted(
            [
                {
                    "dish_id": i["dish_id"],
                    "quantity": int(i["quantity"]),
                    "unit_price": round(float(i["unit_price"]), 2),
                }
                for i in items
            ],
            key=lambda x: x["dish_id"],
        ),
    }
    encoded = json.dumps(canonical, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def preview_order(db: Session, user: User) -> OrderPreviewResponse:
    settings = get_settings()
    cart = get_or_create_cart(db, user)
    cart_items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    if not cart_items or not cart.restaurant_id:
        raise GuardrailError("Your cart is empty.", code="EMPTY_CART", status_code=400)

    rest = db.get(Restaurant, cart.restaurant_id)
    if not rest:
        raise GuardrailError("Restaurant not found.", code="RESTAURANT_NOT_FOUND", status_code=404)

    max_prep = 10
    snapshot_items: list[dict] = []
    for item in cart_items:
        dish = db.get(Dish, item.dish_id)
        if not dish:
            raise GuardrailError(f"Dish '{item.dish_id}' no longer exists.", code="DISH_NOT_FOUND", status_code=404)
        validate_dish_for_user(dish, rest, user)
        max_prep = max(max_prep, dish.prep_minutes)
        snapshot_items.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": float(dish.price),
            }
        )

    cart_resp = serialize_cart(db, cart)
    u_lat, u_lng, _ = resolve_user_location(db, user)
    eta_mins, _ = calculate_delivery_eta(max_prep, u_lat, u_lng, rest.lat, rest.lng)

    requires_high_value_ack = cart_resp.total_amount > settings.HIGH_VALUE_ORDER_THRESHOLD
    budget_warning = None
    if user.profile and cart_resp.total_amount > float(user.profile.default_budget):
        budget_warning = (
            f"Order total (₹{cart_resp.total_amount:.2f}) exceeds your default budget "
            f"(₹{float(user.profile.default_budget):.2f})."
        )

    invalidate_pending_confirmations(db, user.id)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=settings.CONFIRMATION_TTL_SECONDS)
    token = secrets.token_urlsafe(32)
    cart_hash = compute_cart_hash(rest.id, snapshot_items)

    confirmation = OrderConfirmation(
        confirmation_token=token,
        user_id=user.id,
        restaurant_id=rest.id,
        cart_snapshot={"restaurant_id": rest.id, "items": snapshot_items},
        cart_hash=cart_hash,
        total_amount=cart_resp.total_amount,
        delivery_eta_mins=eta_mins,
        requires_high_value_ack=requires_high_value_ack,
        expires_at=expires_at,
    )
    db.add(confirmation)
    db.commit()

    return OrderPreviewResponse(
        confirmation_id=token,
        restaurant_id=rest.id,
        restaurant_name=rest.name,
        items=cart_resp.items,
        total_amount=cart_resp.total_amount,
        delivery_eta_mins=eta_mins,
        expires_at=expires_at,
        requires_high_value_ack=requires_high_value_ack,
        budget_warning=budget_warning,
        safety_checks={
            "diet_verified": True,
            "allergens_verified": True,
            "restaurant_open": True,
        },
    )


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_acknowledged: bool = False,
) -> OrderResponse:
    conf = db.scalar(
        select(OrderConfirmation).where(OrderConfirmation.confirmation_token == confirmation_id)
    )
    if not conf or conf.user_id != user.id:
        raise GuardrailError("Invalid confirmation ID.", code="INVALID_CONFIRMATION", status_code=403)

    if conf.used_at is not None:
        raise GuardrailError("Confirmation ID has already been used.", code="CONFIRMATION_REUSED", status_code=409)

    if conf.invalidated_at is not None:
        raise GuardrailError(
            "Confirmation ID was invalidated because the cart changed. Please preview the order again.",
            code="CONFIRMATION_INVALIDATED",
            status_code=409,
        )

    now = datetime.now(timezone.utc)
    if _as_utc(conf.expires_at) <= now:
        raise GuardrailError(
            "Confirmation ID has expired. Please preview the order again.",
            code="CONFIRMATION_EXPIRED",
            status_code=400,
        )

    if conf.requires_high_value_ack and not high_value_acknowledged:
        raise GuardrailError(
            "Orders above ₹2,000 require explicit high-value acknowledgement.",
            code="HIGH_VALUE_ACK_REQUIRED",
            status_code=400,
        )

    cart = get_or_create_cart(db, user)
    cart_items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    if not cart_items or not cart.restaurant_id:
        raise GuardrailError("Your cart is empty.", code="EMPTY_CART", status_code=400)

    rest = db.get(Restaurant, cart.restaurant_id)
    if not rest:
        raise GuardrailError("Restaurant not found.", code="RESTAURANT_NOT_FOUND", status_code=404)

    current_items: list[dict] = []
    for item in cart_items:
        dish = db.get(Dish, item.dish_id)
        if not dish:
            raise GuardrailError(f"Dish '{item.dish_id}' not found.", code="DISH_NOT_FOUND", status_code=404)
        validate_dish_for_user(dish, rest, user)
        current_items.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "quantity": item.quantity,
                "unit_price": float(dish.price),
            }
        )

    current_hash = compute_cart_hash(rest.id, current_items)
    if current_hash != conf.cart_hash:
        raise GuardrailError(
            "Cart has changed since preview. Please preview the order again.",
            code="CART_MODIFIED",
            status_code=409,
        )

    _, _, address_snapshot = resolve_user_location(db, user)
    conf.used_at = now

    order = Order(
        user_id=user.id,
        restaurant_id=rest.id,
        confirmation_id=conf.id,
        status="PLACED",
        total_amount=float(conf.total_amount),
        delivery_eta_mins=conf.delivery_eta_mins,
        delivery_address_snapshot=address_snapshot,
    )
    db.add(order)
    db.flush()

    for ci in current_items:
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=ci["dish_id"],
                dish_name=ci["dish_name"],
                quantity=ci["quantity"],
                unit_price=ci["unit_price"],
            )
        )

    for item in cart_items:
        db.delete(item)
    cart.restaurant_id = None

    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


def _serialize_order(db: Session, order: Order) -> OrderResponse:
    rest = db.get(Restaurant, order.restaurant_id)
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    return OrderResponse(
        id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=rest.name if rest else None,
        status=order.status,
        total_amount=float(order.total_amount),
        delivery_eta_mins=order.delivery_eta_mins,
        delivery_address_snapshot=order.delivery_address_snapshot,
        items=[
            OrderItemResponse(
                dish_id=i.dish_id,
                dish_name=i.dish_name,
                quantity=i.quantity,
                unit_price=float(i.unit_price),
            )
            for i in items
        ],
        created_at=order.created_at,
        updated_at=order.updated_at,
    )


def _sync_order_lifecycle(db: Session, order: Order) -> None:
    """Catch up order status based on elapsed time so Render free-tier sleep never stalls tracking."""
    if order.status not in ORDER_STATUS_FLOW[:-1]:
        return
    interval = max(1, get_settings().ORDER_SIMULATOR_INTERVAL_SECONDS)
    now = datetime.now(timezone.utc)
    elapsed = (now - _as_utc(order.updated_at)).total_seconds()
    steps = int(elapsed // interval)
    if steps > 0:
        idx = ORDER_STATUS_FLOW.index(order.status)
        new_idx = min(len(ORDER_STATUS_FLOW) - 1, idx + steps)
        if new_idx != idx:
            order.status = ORDER_STATUS_FLOW[new_idx]
            order.updated_at = now
            db.commit()
            db.refresh(order)


def track_order(db: Session, user: User, order_id: str) -> OrderResponse:
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:
        raise GuardrailError("Order not found.", code="ORDER_NOT_FOUND", status_code=404)
    _sync_order_lifecycle(db, order)
    return _serialize_order(db, order)


def list_orders(db: Session, user: User) -> list[OrderResponse]:
    orders = db.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc())
    ).all()
    for o in orders:
        _sync_order_lifecycle(db, o)
    return [_serialize_order(db, o) for o in orders]


def cancel_order(db: Session, user: User, order_id: str) -> OrderResponse:
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:
        raise GuardrailError("Order not found.", code="ORDER_NOT_FOUND", status_code=404)
    if order.status not in CANCELLABLE_STATUSES:
        raise GuardrailError(
            f"Order in status '{order.status}' can no longer be cancelled.",
            code="CANNOT_CANCEL",
            status_code=400,
        )
    order.status = "CANCELLED"
    order.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(order)
    return _serialize_order(db, order)


def advance_simulated_orders(db: Session, min_age_seconds: int | None = None) -> int:
    settings = get_settings()
    age = settings.ORDER_SIMULATOR_INTERVAL_SECONDS if min_age_seconds is None else min_age_seconds
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=age)

    active_orders = db.scalars(
        select(Order).where(Order.status.in_(ORDER_STATUS_FLOW[:-1]))
    ).all()

    updated = 0
    now = datetime.now(timezone.utc)
    for order in active_orders:
        if _as_utc(order.updated_at) <= cutoff:
            idx = ORDER_STATUS_FLOW.index(order.status)
            order.status = ORDER_STATUS_FLOW[idx + 1]
            order.updated_at = now
            updated += 1

    if updated:
        db.commit()
    return updated
