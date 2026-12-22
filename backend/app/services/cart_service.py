from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem, OrderConfirmation
from app.models.user import User
from app.schemas.commerce import CartItemResponse, CartResponse
from app.services.guardrails import GuardrailError, validate_dish_for_user


def invalidate_pending_confirmations(db: Session, user_id: str) -> None:
    now = datetime.now(timezone.utc)
    pending = db.scalars(
        select(OrderConfirmation).where(
            OrderConfirmation.user_id == user_id,
            OrderConfirmation.used_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
        )
    ).all()
    for conf in pending:
        conf.invalidated_at = now


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    if not cart:
        cart = Cart(user_id=user.id, restaurant_id=None)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def serialize_cart(db: Session, cart: Cart) -> CartResponse:
    items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    rest_name = None
    if cart.restaurant_id:
        rest = db.get(Restaurant, cart.restaurant_id)
        rest_name = rest.name if rest else None

    resp_items: list[CartItemResponse] = []
    total = 0.0
    count = 0
    for item in items:
        dish = db.get(Dish, item.dish_id)
        if not dish:
            continue
        unit_price = float(item.unit_price)
        line_total = round(unit_price * item.quantity, 2)
        total += line_total
        count += item.quantity
        resp_items.append(
            CartItemResponse(
                id=item.id,
                dish_id=item.dish_id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                allergens=dish.allergens or [],
                quantity=item.quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    return CartResponse(
        cart_id=cart.id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=rest_name,
        items=resp_items,
        total_amount=round(total, 2),
        item_count=count,
    )


def add_to_cart(db: Session, user: User, dish_id: str, quantity: int = 1) -> CartResponse:
    if quantity <= 0:
        raise GuardrailError("Quantity must be at least 1.", code="INVALID_QUANTITY")

    dish = db.get(Dish, dish_id)
    if not dish:
        raise GuardrailError(f"Dish '{dish_id}' not found.", code="DISH_NOT_FOUND", status_code=404)

    rest = db.get(Restaurant, dish.restaurant_id)
    if not rest:
        raise GuardrailError(f"Restaurant '{dish.restaurant_id}' not found.", code="RESTAURANT_NOT_FOUND", status_code=404)

    validate_dish_for_user(dish, rest, user)

    cart = get_or_create_cart(db, user)
    existing_items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()

    if cart.restaurant_id and cart.restaurant_id != rest.id and existing_items:
        raise GuardrailError(
            f"Your cart currently has items from another restaurant ({cart.restaurant_id}). "
            "Clear your cart before ordering from a different restaurant.",
            code="MULTIPLE_RESTAURANTS",
            status_code=400,
        )

    cart.restaurant_id = rest.id
    existing = db.scalar(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
    )
    if existing:
        existing.quantity += quantity
        existing.unit_price = float(dish.price)
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price=float(dish.price),
            )
        )

    invalidate_pending_confirmations(db, user.id)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)


def update_cart_item(db: Session, user: User, dish_id: str, quantity: int) -> CartResponse:
    cart = get_or_create_cart(db, user)
    item = db.scalar(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id)
    )
    if not item:
        raise GuardrailError(f"Dish '{dish_id}' is not in your cart.", code="ITEM_NOT_IN_CART", status_code=404)

    if quantity <= 0:
        db.delete(item)
        db.flush()
        remaining = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
        if not remaining:
            cart.restaurant_id = None
    else:
        item.quantity = quantity

    invalidate_pending_confirmations(db, user.id)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)


def remove_cart_item(db: Session, user: User, dish_id: str) -> CartResponse:
    return update_cart_item(db, user, dish_id, 0)


def clear_cart(db: Session, user: User) -> CartResponse:
    cart = get_or_create_cart(db, user)
    items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    for item in items:
        db.delete(item)
    cart.restaurant_id = None
    invalidate_pending_confirmations(db, user.id)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart)
