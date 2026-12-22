import math
from sqlalchemy.orm import Session

from app.core.constants import CITY_COORDINATES
from app.models.user import Address, User

TRAVEL_MINS_PER_KM = 3.0
DISPATCH_BUFFER_MINS = 5


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def calculate_delivery_eta(
    prep_minutes: int,
    user_lat: float,
    user_lng: float,
    rest_lat: float,
    rest_lng: float,
) -> tuple[int, float]:
    """ETA = dish prep_minutes + ceil(distance_km * 3.0) + 5 mins dispatch buffer."""
    dist_km = haversine_km(user_lat, user_lng, rest_lat, rest_lng)
    travel_mins = math.ceil(dist_km * TRAVEL_MINS_PER_KM)
    eta = int(prep_minutes) + travel_mins + DISPATCH_BUFFER_MINS
    return eta, round(dist_km, 2)


def resolve_user_location(db: Session, user: User) -> tuple[float, float, dict]:
    addr = (
        db.query(Address)
        .filter(Address.user_id == user.id)
        .order_by(Address.is_default.desc())
        .first()
    )
    if addr:
        return addr.latitude, addr.longitude, {
            "label": addr.label,
            "line1": addr.line1,
            "city": addr.city,
            "pincode": addr.pincode,
            "latitude": addr.latitude,
            "longitude": addr.longitude,
        }
    city = user.profile.preferred_city if user.profile else "Bengaluru"
    lat, lng = CITY_COORDINATES.get(city, CITY_COORDINATES["Bengaluru"])
    return lat, lng, {
        "label": "Default",
        "line1": f"{city} City Center",
        "city": city,
        "pincode": "560001",
        "latitude": lat,
        "longitude": lng,
    }
