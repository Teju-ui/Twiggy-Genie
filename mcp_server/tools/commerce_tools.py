import sys
from pathlib import Path
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.base import SessionLocal  # noqa: E402
from app.services import cart_service, catalog_service, order_service  # noqa: E402
from app.services.guardrails import GuardrailError  # noqa: E402
from mcp_server.auth.bearer import get_authenticated_user  # noqa: E402
from mcp_server.tools.schemas import (  # noqa: E402
    CartItemOut,
    CartResult,
    DishSummary,
    GetMenuResult,
    OrderItemOut,
    OrderResult,
    PreviewOrderResult,
    RestaurantSummary,
    SearchRestaurantsResult,
)


def _to_cart_result(cart) -> CartResult:
    return CartResult(
        cart_id=cart.cart_id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant_name,
        items=[
            CartItemOut(
                dish_id=i.dish_id,
                dish_name=i.dish_name,
                veg_type=i.veg_type,
                jain_friendly=i.jain_friendly,
                allergens=i.allergens,
                quantity=i.quantity,
                unit_price=i.unit_price,
                line_total=i.line_total,
            )
            for i in cart.items
        ],
        total_amount=cart.total_amount,
        item_count=cart.item_count,
    )


def _to_order_result(o) -> OrderResult:
    return OrderResult(
        order_id=o.id,
        restaurant_id=o.restaurant_id,
        restaurant_name=o.restaurant_name,
        status=o.status,
        total_amount=o.total_amount,
        delivery_eta_mins=o.delivery_eta_mins,
        delivery_address=o.delivery_address_snapshot,
        items=[
            OrderItemOut(
                dish_id=i.dish_id,
                dish_name=i.dish_name,
                quantity=i.quantity,
                unit_price=i.unit_price,
            )
            for i in o.items
        ],
        created_at=o.created_at.isoformat(),
        updated_at=o.updated_at.isoformat(),
    )


def register_commerce_tools(mcp: MCPServer) -> None:
    @mcp.tool(
        name="search_restaurants",
        description=(
            "Search open restaurants and matching dishes filtered by city, cuisine, query, "
            "max price, rating, spice level, Jain compatibility, allergens, and max delivery ETA. "
            "Automatically respects the authenticated user's diet and allergen profile."
        ),
    )
    def search_restaurants(
        city: Annotated[str | None, Field(description="City name, e.g. Bengaluru, Mumbai")] = None,
        cuisine: Annotated[str | None, Field(description="Cuisine filter, e.g. South Indian, Biryani")] = None,
        query: Annotated[str | None, Field(description="Keyword in dish or restaurant name")] = None,
        veg_type: Annotated[str | None, Field(description="Optional dish filter: veg, egg, or nonveg")] = None,
        max_price: Annotated[float | None, Field(description="Maximum dish price in INR", gt=0)] = None,
        min_rating: Annotated[float | None, Field(description="Minimum restaurant rating (0-5)", ge=0, le=5)] = None,
        min_spice: Annotated[int | None, Field(description="Minimum spice level (0-5)", ge=0, le=5)] = None,
        max_spice: Annotated[int | None, Field(description="Maximum spice level (0-5)", ge=0, le=5)] = None,
        jain_friendly: Annotated[bool | None, Field(description="Require Jain-friendly dishes")] = None,
        exclude_allergens: Annotated[list[str] | None, Field(description="Extra allergens to exclude")] = None,
        max_eta_mins: Annotated[int | None, Field(description="Maximum delivery ETA in minutes", gt=0)] = None,
        limit: Annotated[int, Field(description="Max restaurants to return (1-30)", ge=1, le=30)] = 10,
    ) -> SearchRestaurantsResult:
        with SessionLocal() as db:
            user = get_authenticated_user(db)
            target_city = city or (user.profile.preferred_city if user.profile else None)
            results = catalog_service.search_restaurants(
                db=db,
                user=user,
                city=target_city,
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
                only_open=True,
                limit=limit,
            )
            summaries = [
                RestaurantSummary(
                    id=r.id,
                    name=r.name,
                    city=r.city,
                    cuisine=r.cuisine,
                    rating=r.rating,
                    open_hours=r.open_hours,
                    is_open=r.is_open,
                    price_band=r.price_band,
                    estimated_eta_mins=r.estimated_eta_mins,
                    distance_km=r.distance_km,
                    matching_dishes=[
                        DishSummary(
                            id=d.id,
                            name=d.name,
                            veg_type=d.veg_type,
                            jain_friendly=d.jain_friendly,
                            spice_level=d.spice_level,
                            allergens=d.allergens,
                            price=d.price,
                            prep_minutes=d.prep_minutes,
                            rating=d.rating,
                        )
                        for d in r.matching_dishes
                    ],
                )
                for r in results
            ]
            return SearchRestaurantsResult(restaurants=summaries, total_found=len(summaries))

    @mcp.tool(
        name="get_menu",
        description="Retrieve the menu of a specific restaurant by its ID (e.g. R001).",
    )
    def get_menu(
        restaurant_id: Annotated[str, Field(description="Restaurant ID, e.g. R001")],
        veg_type: Annotated[str | None, Field(description="Optional filter: veg, egg, nonveg")] = None,
        max_price: Annotated[float | None, Field(description="Max dish price in INR", gt=0)] = None,
        jain_friendly: Annotated[bool | None, Field(description="Only Jain-friendly dishes")] = None,
        min_spice: Annotated[int | None, Field(description="Minimum spice level (0-5)", ge=0, le=5)] = None,
    ) -> GetMenuResult:
        with SessionLocal() as db:
            user = get_authenticated_user(db)
            menu = catalog_service.get_menu(
                db=db,
                restaurant_id=restaurant_id,
                user=user,
                veg_type=veg_type,
                max_price=max_price,
                jain_friendly=jain_friendly,
                min_spice=min_spice,
            )
            if not menu:
                raise ToolError(f"Restaurant '{restaurant_id}' not found.")
            r = menu.restaurant
            return GetMenuResult(
                restaurant=RestaurantSummary(
                    id=r.id,
                    name=r.name,
                    city=r.city,
                    cuisine=r.cuisine,
                    rating=r.rating,
                    open_hours=r.open_hours,
                    is_open=r.is_open,
                    price_band=r.price_band,
                    estimated_eta_mins=r.estimated_eta_mins,
                    distance_km=r.distance_km,
                ),
                dishes=[
                    DishSummary(
                        id=d.id,
                        name=d.name,
                        veg_type=d.veg_type,
                        jain_friendly=d.jain_friendly,
                        spice_level=d.spice_level,
                        allergens=d.allergens,
                        price=d.price,
                        prep_minutes=d.prep_minutes,
                        rating=d.rating,
                    )
                    for d in menu.dishes
                ],
                total_dishes=len(menu.dishes),
            )

    @mcp.tool(
        name="add_to_cart",
        description=(
            "Add a dish to the authenticated user's cart. Enforces open-restaurant, "
            "dietary, and allergen guardrails."
        ),
    )
    def add_to_cart(
        dish_id: Annotated[str, Field(description="Dish ID, e.g. D0001")],
        quantity: Annotated[int, Field(description="Quantity to add (1-20)", ge=1, le=20)] = 1,
    ) -> CartResult:
        with SessionLocal() as db:
            user = get_authenticated_user(db)
            try:
                cart = cart_service.add_to_cart(db, user, dish_id=dish_id, quantity=quantity)
                return _to_cart_result(cart)
            except GuardrailError as exc:
                raise ToolError(f"[{exc.code}] {exc.message}") from exc

    @mcp.tool(
        name="view_cart",
        description="View the authenticated user's current cart contents and total.",
    )
    def view_cart() -> CartResult:
        with SessionLocal() as db:
            user = get_authenticated_user(db)
            cart = cart_service.get_or_create_cart(db, user)
            return _to_cart_result(cart_service.serialize_cart(db, cart))

    @mcp.tool(
        name="preview_order",
        description=(
            "Validate cart safety constraints, calculate final total and ETA, and generate "
            "a server-side single-use confirmation_id required before calling place_order."
        ),
    )
    def preview_order() -> PreviewOrderResult:
        with SessionLocal() as db:
            user = get_authenticated_user(db)
            try:
                prev = order_service.preview_order(db, user)
                return PreviewOrderResult(
                    confirmation_id=prev.confirmation_id,
                    restaurant_id=prev.restaurant_id,
                    restaurant_name=prev.restaurant_name,
                    items=[
                        CartItemOut(
                            dish_id=i.dish_id,
                            dish_name=i.dish_name,
                            veg_type=i.veg_type,
                            jain_friendly=i.jain_friendly,
                            allergens=i.allergens,
                            quantity=i.quantity,
                            unit_price=i.unit_price,
                            line_total=i.line_total,
                        )
                        for i in prev.items
                    ],
                    total_amount=prev.total_amount,
                    delivery_eta_mins=prev.delivery_eta_mins,
                    expires_at=prev.expires_at.isoformat(),
                    requires_high_value_ack=prev.requires_high_value_ack,
                    budget_warning=prev.budget_warning,
                    safety_checks=prev.safety_checks,
                )
            except GuardrailError as exc:
                raise ToolError(f"[{exc.code}] {exc.message}") from exc

    @mcp.tool(
        name="place_order",
        description=(
            "Place an order using a valid, non-expired confirmation_id from preview_order. "
            "Only call after explicit user approval."
        ),
    )
    def place_order(
        confirmation_id: Annotated[str, Field(description="Server-generated confirmation_id from preview_order")],
        high_value_acknowledged: Annotated[
            bool, Field(description="Must be true if order total exceeds INR 2000")
        ] = False,
    ) -> OrderResult:
        with SessionLocal() as db:
            user = get_authenticated_user(db)
            try:
                order = order_service.place_order(
                    db=db,
                    user=user,
                    confirmation_id=confirmation_id,
                    high_value_acknowledged=high_value_acknowledged,
                )
                return _to_order_result(order)
            except GuardrailError as exc:
                raise ToolError(f"[{exc.code}] {exc.message}") from exc

    @mcp.tool(
        name="track_order",
        description="Track the current status and ETA of an order belonging to the authenticated user.",
    )
    def track_order(
        order_id: Annotated[str, Field(description="Order UUID to track")],
    ) -> OrderResult:
        with SessionLocal() as db:
            user = get_authenticated_user(db)
            try:
                order = order_service.track_order(db, user, order_id)
                return _to_order_result(order)
            except GuardrailError as exc:
                raise ToolError(f"[{exc.code}] {exc.message}") from exc

    @mcp.tool(
        name="cancel_order",
        description="Cancel an order if it is still in a cancellable state (PLACED or ACCEPTED).",
    )
    def cancel_order(
        order_id: Annotated[str, Field(description="Order UUID to cancel")],
    ) -> OrderResult:
        with SessionLocal() as db:
            user = get_authenticated_user(db)
            try:
                order = order_service.cancel_order(db, user, order_id)
                return _to_order_result(order)
            except GuardrailError as exc:
                raise ToolError(f"[{exc.code}] {exc.message}") from exc
