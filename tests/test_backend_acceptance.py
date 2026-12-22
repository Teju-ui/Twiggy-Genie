from app.database.base import SessionLocal
from app.models.catalog import Dish, Restaurant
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


def test_all_four_diets_against_dataset(client):
    with SessionLocal() as db:
        open_dishes = (
            db.query(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .filter(Restaurant.is_open.is_(True))
            .all()
        )
        veg_dish = next(d for d in open_dishes if d.veg_type == "veg")
        egg_dish = next(d for d in open_dishes if d.veg_type == "egg")
        nonveg_dish = next(d for d in open_dishes if d.veg_type == "nonveg")
        jain_dish = next(d for d in open_dishes if d.veg_type == "veg" and d.jain_friendly)
        non_jain_veg_dish = next(d for d in open_dishes if d.veg_type == "veg" and not d.jain_friendly)

    # 1. veg: allows veg, rejects egg and nonveg
    h_veg = _eval_headers(client, diet="veg")
    assert client.post("/api/cart/items", headers=h_veg, json={"dish_id": veg_dish.id, "quantity": 1}).status_code == 200
    assert client.post("/api/cart/items", headers=h_veg, json={"dish_id": egg_dish.id, "quantity": 1}).status_code == 400
    assert client.post("/api/cart/items", headers=h_veg, json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code == 400

    # 2. eggetarian: allows veg and egg, rejects nonveg
    h_egg = _eval_headers(client, diet="eggetarian")
    assert client.post("/api/cart/items", headers=h_egg, json={"dish_id": egg_dish.id, "quantity": 1}).status_code == 200
    assert client.post("/api/cart/items", headers=h_egg, json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code == 400

    # 3. jain: allows jain_friendly veg, rejects non-jain veg, egg, nonveg
    h_jain = _eval_headers(client, diet="jain")
    assert client.post("/api/cart/items", headers=h_jain, json={"dish_id": jain_dish.id, "quantity": 1}).status_code == 200
    assert client.post("/api/cart/items", headers=h_jain, json={"dish_id": non_jain_veg_dish.id, "quantity": 1}).status_code == 400
    assert client.post("/api/cart/items", headers=h_jain, json={"dish_id": egg_dish.id, "quantity": 1}).status_code == 400
    assert client.post("/api/cart/items", headers=h_jain, json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code == 400

    # 4. nonveg: allows veg, egg, nonveg
    h_nonveg = _eval_headers(client, diet="nonveg")
    assert client.post("/api/cart/items", headers=h_nonveg, json={"dish_id": nonveg_dish.id, "quantity": 1}).status_code == 200


def test_allergen_normalization_aliases(client):
    h = _eval_headers(client, diet="nonveg", allergens=["peanuts", "tree nuts"])
    prof = client.get("/api/profile", headers=h).json()
    assert prof["allergens"] == ["peanut", "tree_nut"]

    with SessionLocal() as db:
        open_dishes = (
            db.query(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .filter(Restaurant.is_open.is_(True))
            .all()
        )
        treenut_dish = next(d for d in open_dishes if "tree_nut" in (d.allergens or []))

    res = client.post("/api/cart/items", headers=h, json={"dish_id": treenut_dish.id, "quantity": 1})
    assert res.status_code == 400
    assert res.json()["code"] == "ALLERGEN_VIOLATION"


def test_eta_uses_real_user_and_restaurant_coordinates(client):
    h = _eval_headers(client, diet="veg", city="Bengaluru")
    r001 = client.get("/api/restaurants/R001", headers=h).json()
    assert r001["estimated_eta_mins"] is not None
    assert r001["distance_km"] > 0

    # Move user address right next to R001
    client.post(
        "/api/profile/addresses",
        headers=h,
        json={
            "label": "Near R001",
            "line1": "Next Door",
            "city": "Bengaluru",
            "latitude": r001["lat"],
            "longitude": r001["lng"],
            "is_default": True,
        },
    )
    r001_near = client.get("/api/restaurants/R001", headers=h).json()
    assert r001_near["distance_km"] == 0.0
    assert r001_near["estimated_eta_mins"] < r001["estimated_eta_mins"]
    expected_eta, _ = calculate_delivery_eta(15, r001["lat"], r001["lng"], r001["lat"], r001["lng"])
    assert r001_near["estimated_eta_mins"] == expected_eta


def test_cross_user_confirmation_and_closed_restaurant_at_preview_and_place(client):
    h1 = _eval_headers(client, diet="nonveg", budget=2000)
    h2 = _eval_headers(client, diet="nonveg", budget=2000)

    client.post("/api/cart/items", headers=h1, json={"dish_id": "D0001", "quantity": 1})
    prev1 = client.post("/api/orders/preview", headers=h1).json()

    # User 2 cannot use User 1's confirmation_id
    client.post("/api/cart/items", headers=h2, json={"dish_id": "D0001", "quantity": 1})
    cross = client.post("/api/orders", headers=h2, json={"confirmation_id": prev1["confirmation_id"]})
    assert cross.status_code == 403
    assert cross.json()["code"] == "INVALID_CONFIRMATION"

    # Simulate R001 closing AFTER D0001 was added to cart -> preview and place must both reject
    with SessionLocal() as db:
        rest = db.get(Restaurant, "R001")
        rest.is_open = False
        db.commit()

    try:
        prev_closed = client.post("/api/orders/preview", headers=h1)
        assert prev_closed.status_code == 400
        assert prev_closed.json()["code"] == "RESTAURANT_CLOSED"

        place_closed = client.post("/api/orders", headers=h1, json={"confirmation_id": prev1["confirmation_id"]})
        assert place_closed.status_code == 400
        assert place_closed.json()["code"] == "RESTAURANT_CLOSED"
    finally:
        with SessionLocal() as db:
            rest = db.get(Restaurant, "R001")
            rest.is_open = True
            db.commit()
