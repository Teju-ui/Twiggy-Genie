from datetime import datetime, timedelta, timezone

from app.database.base import SessionLocal
from app.models.catalog import Dish, Restaurant
from app.models.commerce import OrderConfirmation
from app.services.eta import calculate_delivery_eta


def _eval_headers(client, diet="nonveg", allergens=None, city="Bengaluru", budget=1000):
    res = client.post(
        "/api/eval/token",
        json={
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
            "budget": budget,
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_restaurant_search_filters_and_menu(client):
    headers = _eval_headers(client, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)

    res = client.get(
        "/api/restaurants",
        headers=headers,
        params={"city": "Bengaluru", "max_price": 300, "min_spice": 3, "only_open": True},
    )
    assert res.status_code == 200
    rests = res.json()
    assert len(rests) > 0
    for r in rests:
        assert r["city"] == "Bengaluru"
        assert r["is_open"] is True
        assert r["estimated_eta_mins"] is not None
        for d in r["matching_dishes"]:
            assert d["veg_type"] == "veg"
            assert d["price"] <= 300
            assert d["spice_level"] >= 3
            assert "peanut" not in d["allergens"]

    # Menu retrieval for R001
    menu = client.get("/api/restaurants/R001/menu", headers=headers)
    assert menu.status_code == 200
    assert menu.json()["restaurant"]["id"] == "R001"
    assert len(menu.json()["dishes"]) == 25


def test_distance_based_eta_calculation():
    eta_near, dist_near = calculate_delivery_eta(10, 12.9716, 77.5946, 12.9750, 77.5980)
    eta_far, dist_far = calculate_delivery_eta(10, 12.9716, 77.5946, 13.0716, 77.6946)
    assert dist_far > dist_near
    assert eta_far > eta_near
    assert eta_near >= 15


def test_closed_restaurant_and_guardrails(client):
    # R013 is closed in dataset
    headers = _eval_headers(client, diet="veg", allergens=["peanut"])
    with SessionLocal() as db:
        closed_dish = db.query(Dish).filter(Dish.restaurant_id == "R013").first()
        nonveg_dish = (
            db.query(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .filter(Restaurant.is_open.is_(True), Dish.veg_type == "nonveg")
            .first()
        )
        peanut_dish = (
            db.query(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .filter(Restaurant.is_open.is_(True), Dish.veg_type == "veg")
            .all()
        )
        peanut_dish = next(d for d in peanut_dish if "peanut" in (d.allergens or []))

    # Closed restaurant rejected
    r_closed = client.post("/api/cart/items", headers=headers, json={"dish_id": closed_dish.id, "quantity": 1})
    assert r_closed.status_code == 400
    assert r_closed.json()["code"] == "RESTAURANT_CLOSED"

    # Nonveg dish rejected for veg user
    r_diet = client.post("/api/cart/items", headers=headers, json={"dish_id": nonveg_dish.id, "quantity": 1})
    assert r_diet.status_code == 400
    assert r_diet.json()["code"] == "DIET_VIOLATION"

    # Peanut dish rejected for peanut-allergic user
    r_allergen = client.post("/api/cart/items", headers=headers, json={"dish_id": peanut_dish.id, "quantity": 1})
    assert r_allergen.status_code == 400
    assert r_allergen.json()["code"] == "ALLERGEN_VIOLATION"


def test_cart_confirmation_security_and_order_lifecycle(client):
    headers = _eval_headers(client, diet="nonveg", allergens=[], budget=5000)

    # Add D0001 (R001)
    res = client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 1})
    assert res.status_code == 200
    assert res.json()["item_count"] == 1

    # Preview order -> generates confirmation_id
    prev = client.post("/api/orders/preview", headers=headers)
    assert prev.status_code == 200
    conf_id = prev.json()["confirmation_id"]

    # Modifying cart after preview invalidates confirmation
    client.patch("/api/cart/items/D0001", headers=headers, json={"quantity": 2})
    place_invalidated = client.post("/api/orders", headers=headers, json={"confirmation_id": conf_id})
    assert place_invalidated.status_code == 409
    assert place_invalidated.json()["code"] == "CONFIRMATION_INVALIDATED"

    # Fake confirmation rejected
    place_fake = client.post("/api/orders", headers=headers, json={"confirmation_id": "fake-token-12345"})
    assert place_fake.status_code == 403

    # Re-preview and test expiration
    prev2 = client.post("/api/orders/preview", headers=headers)
    conf_id2 = prev2.json()["confirmation_id"]
    with SessionLocal() as db:
        row = db.query(OrderConfirmation).filter(OrderConfirmation.confirmation_token == conf_id2).first()
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        db.commit()
    place_exp = client.post("/api/orders", headers=headers, json={"confirmation_id": conf_id2})
    assert place_exp.status_code == 400
    assert place_exp.json()["code"] == "CONFIRMATION_EXPIRED"

    # Re-preview and place valid order
    prev3 = client.post("/api/orders/preview", headers=headers)
    conf_id3 = prev3.json()["confirmation_id"]
    order_res = client.post("/api/orders", headers=headers, json={"confirmation_id": conf_id3})
    assert order_res.status_code == 201
    order_id = order_res.json()["id"]
    assert order_res.json()["status"] == "PLACED"

    # Reuse of confirmation rejected
    reuse = client.post("/api/orders", headers=headers, json={"confirmation_id": conf_id3})
    assert reuse.status_code == 409
    assert reuse.json()["code"] == "CONFIRMATION_REUSED"

    # Simulate lifecycle: PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    for expected in ("ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"):
        sim = client.post("/api/orders/simulate", headers=headers, params={"min_age_seconds": 0})
        assert sim.status_code == 200
        tracked = client.get(f"/api/orders/{order_id}", headers=headers)
        assert tracked.json()["status"] == expected

    # Cannot cancel delivered order
    cancel_delivered = client.post(f"/api/orders/{order_id}/cancel", headers=headers)
    assert cancel_delivered.status_code == 400
    assert cancel_delivered.json()["code"] == "CANNOT_CANCEL"


def test_high_value_order_ack_and_cancellation(client):
    headers = _eval_headers(client, diet="nonveg", allergens=[], budget=5000)

    # Add enough quantity of D0001 (343 each * 7 = 2401 > 2000)
    client.post("/api/cart/items", headers=headers, json={"dish_id": "D0001", "quantity": 7})
    prev = client.post("/api/orders/preview", headers=headers).json()
    assert prev["requires_high_value_ack"] is True

    # Placing without ack fails
    fail = client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": prev["confirmation_id"], "high_value_acknowledged": False},
    )
    assert fail.status_code == 400
    assert fail.json()["code"] == "HIGH_VALUE_ACK_REQUIRED"

    # Placing with ack succeeds
    ok = client.post(
        "/api/orders",
        headers=headers,
        json={"confirmation_id": prev["confirmation_id"], "high_value_acknowledged": True},
    )
    assert ok.status_code == 201
    order_id = ok.json()["id"]

    # Cancel while PLACED succeeds
    cancelled = client.post(f"/api/orders/{order_id}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
