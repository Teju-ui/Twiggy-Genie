from app.core.constants import normalize_allergen, normalize_allergens
from app.models.catalog import Dish, Restaurant
from app.models.user import User


class GuardrailError(ValueError):
    def __init__(self, message: str, code: str = "GUARDRAIL_VIOLATION", status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def check_dish_diet(dish: Dish, diet: str) -> str | None:
    diet_norm = (diet or "veg").strip().lower()
    if diet_norm == "veg" and dish.veg_type != "veg":
        return f"'{dish.name}' ({dish.veg_type}) violates your vegetarian diet preference."
    if diet_norm == "jain":
        if dish.veg_type != "veg" or not dish.jain_friendly:
            return f"'{dish.name}' is not Jain-friendly and violates your Jain diet preference."
    if diet_norm == "eggetarian" and dish.veg_type not in {"veg", "egg"}:
        return f"'{dish.name}' ({dish.veg_type}) violates your eggetarian diet preference."
    return None


def check_dish_allergens(dish: Dish, user_allergens: list[str]) -> str | None:
    normalized_user = set(normalize_allergens(user_allergens))
    if not normalized_user:
        return None
    if dish.allergens is None:
        return (
            f"Allergen information for '{dish.name}' is missing. "
            "Cannot confirm it is safe; please choose another dish."
        )
    dish_allergens = {normalize_allergen(a) for a in dish.allergens}
    if dish.veg_type == "egg":
        dish_allergens.add("egg")
    conflicts = sorted(normalized_user & dish_allergens)
    if conflicts:
        return (
            f"'{dish.name}' contains declared allergen(s): {', '.join(conflicts)}."
        )
    return None


def validate_dish_for_user(dish: Dish, restaurant: Restaurant, user: User) -> None:
    if not restaurant.is_open:
        raise GuardrailError(
            f"Restaurant '{restaurant.name}' ({restaurant.id}) is currently closed and cannot accept orders.",
            code="RESTAURANT_CLOSED",
            status_code=400,
        )
    if not dish.is_available:
        raise GuardrailError(
            f"Dish '{dish.name}' ({dish.id}) is currently unavailable.",
            code="DISH_UNAVAILABLE",
            status_code=400,
        )
    if user.profile:
        diet_err = check_dish_diet(dish, user.profile.diet)
        if diet_err:
            raise GuardrailError(diet_err, code="DIET_VIOLATION", status_code=400)
        allergen_err = check_dish_allergens(dish, user.profile.allergens or [])
        if allergen_err:
            raise GuardrailError(allergen_err, code="ALLERGEN_VIOLATION", status_code=400)
