def test_register_login_and_profile(client):
    reg_res = client.post(
        "/api/auth/register",
        json={
            "email": "alice@example.com",
            "password": "password123",
            "full_name": "Alice",
            "diet": "veg",
            "allergens": ["peanuts"],
            "default_budget": 450,
            "preferred_city": "Bengaluru",
        },
    )
    assert reg_res.status_code == 201
    token = reg_res.json()["access_token"]
    assert token

    # Duplicate email rejected
    dup_res = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert dup_res.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login_res = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    assert login_res.status_code == 200
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Profile reflects normalized allergen ("peanut") and default address
    prof = client.get("/api/profile", headers=headers)
    assert prof.status_code == 200
    data = prof.json()
    assert data["diet"] == "veg"
    assert data["allergens"] == ["peanut"]
    assert len(data["addresses"]) == 1

    # Update profile
    upd = client.put(
        "/api/profile",
        headers=headers,
        json={"diet": "jain", "default_budget": 600},
    )
    assert upd.status_code == 200
    assert upd.json()["diet"] == "jain"
    assert upd.json()["default_budget"] == 600.0

    # Add address
    addr = client.post(
        "/api/profile/addresses",
        headers=headers,
        json={
            "label": "Work",
            "line1": "Indiranagar 100ft Rd",
            "city": "Bengaluru",
            "latitude": 12.9784,
            "longitude": 77.6408,
            "is_default": True,
        },
    )
    assert addr.status_code == 201
    assert addr.json()["is_default"] is True


def test_eval_token_endpoint_and_validation(client):
    for diet in ("veg", "jain", "eggetarian", "nonveg"):
        res = client.post(
            "/api/eval/token",
            json={
                "diet": diet,
                "allergens": ["peanuts"],
                "city": "Bengaluru",
                "budget": 500,
            },
        )
        assert res.status_code == 201
        token = res.json()["token"]
        prof = client.get("/api/profile", headers={"Authorization": f"Bearer {token}"})
        assert prof.status_code == 200
        assert prof.json()["diet"] == diet
        assert prof.json()["allergens"] == ["peanut"]

    # Invalid diet rejected
    bad = client.post(
        "/api/eval/token",
        json={"diet": "keto", "allergens": [], "city": "Bengaluru", "budget": 500},
    )
    assert bad.status_code == 422


def test_user_isolation(client):
    u1_token = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]
    u2_token = client.post(
        "/api/eval/token",
        json={"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]

    h1 = {"Authorization": f"Bearer {u1_token}"}
    h2 = {"Authorization": f"Bearer {u2_token}"}

    # User 1 adds D0001 to cart
    add_res = client.post("/api/cart/items", headers=h1, json={"dish_id": "D0001", "quantity": 1})
    assert add_res.status_code == 200

    # User 2's cart must still be empty
    u2_cart = client.get("/api/cart", headers=h2)
    assert u2_cart.status_code == 200
    assert u2_cart.json()["items"] == []

    # User 1 places an order
    prev = client.post("/api/orders/preview", headers=h1).json()
    order = client.post(
        "/api/orders",
        headers=h1,
        json={"confirmation_id": prev["confirmation_id"]},
    ).json()

    # User 2 cannot track or cancel User 1's order
    assert client.get(f"/api/orders/{order['id']}", headers=h2).status_code == 404
    assert client.post(f"/api/orders/{order['id']}/cancel", headers=h2).status_code == 404
