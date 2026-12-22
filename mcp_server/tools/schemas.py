from pydantic import BaseModel, Field


class DishSummary(BaseModel):
    id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: float
    prep_minutes: int
    rating: float


class RestaurantSummary(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    estimated_eta_mins: int | None = None
    distance_km: float | None = None
    matching_dishes: list[DishSummary] = Field(default_factory=list)


class SearchRestaurantsResult(BaseModel):
    restaurants: list[RestaurantSummary]
    total_found: int


class GetMenuResult(BaseModel):
    restaurant: RestaurantSummary
    dishes: list[DishSummary]
    total_dishes: int


class CartItemOut(BaseModel):
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    quantity: int
    unit_price: float
    line_total: float


class CartResult(BaseModel):
    cart_id: str
    restaurant_id: str | None = None
    restaurant_name: str | None = None
    items: list[CartItemOut]
    total_amount: float
    item_count: int


class PreviewOrderResult(BaseModel):
    confirmation_id: str
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemOut]
    total_amount: float
    delivery_eta_mins: int
    expires_at: str
    requires_high_value_ack: bool
    budget_warning: str | None = None
    safety_checks: dict


class OrderItemOut(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float


class OrderResult(BaseModel):
    order_id: str
    restaurant_id: str
    restaurant_name: str | None = None
    status: str
    total_amount: float
    delivery_eta_mins: int
    delivery_address: dict
    items: list[OrderItemOut]
    created_at: str
    updated_at: str
