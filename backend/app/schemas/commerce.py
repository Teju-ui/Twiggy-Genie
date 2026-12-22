from datetime import datetime
from pydantic import BaseModel, Field


class DishResponse(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: float
    prep_minutes: int
    rating: float
    is_available: bool

    model_config = {"from_attributes": True}


class RestaurantResponse(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    estimated_eta_mins: int | None = None
    distance_km: float | None = None
    matching_dishes: list[DishResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class MenuResponse(BaseModel):
    restaurant: RestaurantResponse
    dishes: list[DishResponse]


class CartItemAddRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=20)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(ge=0, le=20)


class CartItemResponse(BaseModel):
    id: str
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    quantity: int
    unit_price: float
    line_total: float


class CartResponse(BaseModel):
    cart_id: str
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartItemResponse]
    total_amount: float
    item_count: int


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    restaurant_id: str
    restaurant_name: str
    items: list[CartItemResponse]
    total_amount: float
    delivery_eta_mins: int
    expires_at: datetime
    requires_high_value_ack: bool
    budget_warning: str | None = None
    safety_checks: dict


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=8, max_length=128)
    high_value_acknowledged: bool = False


class OrderItemResponse(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float


class OrderResponse(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str | None = None
    status: str
    total_amount: float
    delivery_eta_mins: int
    delivery_address_snapshot: dict
    items: list[OrderItemResponse]
    created_at: datetime
    updated_at: datetime
