import os
import socket
import threading
import time
from types import SimpleNamespace

import anyio
import httpx
import pytest
import uvicorn

from app.core.config import get_settings
from app.database.base import SessionLocal
from app.main import create_app
from app.models.agent import AgentConversation
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.services.agent_service import GenieAgent
from app.services.guardrails import check_dish_allergens
from app.services.mcp_client import MCPToolBridge


def _get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def agent_live_url():
    port = _get_free_port()
    app = create_app()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", ws="none")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            if httpx.get(f"{base_url}/health", timeout=1.0).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Agent test server failed to start")

    yield base_url
    server.should_exit = True
    thread.join(timeout=5)


def _make_eval_user(base_url: str, diet="veg", allergens=None, city="Bengaluru", budget=1000):
    res = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert res.status_code == 201
    token = res.json()["token"]
    prof = httpx.get(f"{base_url}/api/profile", headers={"Authorization": f"Bearer {token}"}).json()
    return token, prof["user_id"]


def _fc(name: str, args: dict):
    return SimpleNamespace(name=name, args=args)


def _resp(text: str | None = None, function_calls: list | None = None):
    return SimpleNamespace(text=text, function_calls=function_calls or [], candidates=[])


def test_agent_invokes_all_eight_mcp_tools_multiturn(agent_live_url):
    token, user_id = _make_eval_user(agent_live_url, diet="veg", allergens=["peanut"], budget=1500)
    bridge = MCPToolBridge(mcp_url=f"{agent_live_url}/mcp", bearer_token=token)

    with SessionLocal() as db:
        user = db.get(User, user_id)
        conv = AgentConversation(user_id=user.id, title="8-Tool Flow")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        # Turn 1: Search -> Get Menu -> Add to Cart -> View Cart -> Preview
        turn1_steps = iter([
            _resp(function_calls=[_fc("search_restaurants", {"city": "Bengaluru", "max_price": 400})]),
            _resp(function_calls=[_fc("get_menu", {"restaurant_id": "R001"})]),
            _resp(function_calls=[_fc("add_to_cart", {"dish_id": "D0001", "quantity": 1})]),
            _resp(function_calls=[_fc("view_cart", {})]),
            _resp(function_calls=[_fc("preview_order", {})]),
            _resp(text="Preview ready: Mysore Masala Dosa x1 = ₹343. Reply 'yes' to place the order."),
        ])
        agent1 = GenieAgent(mcp_bridge=bridge, model_caller=lambda **_kw: next(turn1_steps))
        r1 = anyio.run(agent1.run_turn, db, user, conv, "Find me a veg dish at R001 and preview it")
        assert r1.pending_preview is not None
        conf_id = r1.pending_preview["confirmation_id"]
        assert [t.tool_name for t in r1.tool_trace] == [
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
        ]
        assert all(t.ok for t in r1.tool_trace)

        # Turn 2: Explicit confirmation -> place_order -> track_order -> cancel_order
        order_id_holder = {}

        def _turn2_caller(contents, **_kw):
            # Inspect last function_response if place_order already ran
            last_part = contents[-1].parts[0]
            fr = getattr(last_part, "function_response", None)
            if fr and fr.name == "place_order":
                oid = fr.response["result"]["order_id"]
                order_id_holder["id"] = oid
                return _resp(function_calls=[_fc("track_order", {"order_id": oid})])
            if fr and fr.name == "track_order":
                return _resp(function_calls=[_fc("cancel_order", {"order_id": order_id_holder["id"]})])
            if fr and fr.name == "cancel_order":
                return _resp(text="Order placed, tracked, and cancelled as requested.")
            return _resp(function_calls=[_fc("place_order", {"confirmation_id": conf_id})])

        agent2 = GenieAgent(mcp_bridge=bridge, model_caller=_turn2_caller)
        r2 = anyio.run(agent2.run_turn, db, user, conv, "Yes, confirm and place the order, then track and cancel it")
        assert [t.tool_name for t in r2.tool_trace] == ["place_order", "track_order", "cancel_order"]
        assert all(t.ok for t in r2.tool_trace)
        assert r2.latest_order["status"] == "CANCELLED"


def test_agent_clarification_and_multiturn_make_it_two(agent_live_url):
    token, user_id = _make_eval_user(agent_live_url, diet="veg", budget=1500)
    bridge = MCPToolBridge(mcp_url=f"{agent_live_url}/mcp", bearer_token=token)

    with SessionLocal() as db:
        user = db.get(User, user_id)
        conv = AgentConversation(user_id=user.id, title="Clarification")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        # Turn 1: Ambiguous -> asks one clarifying question
        agent_q = GenieAgent(
            mcp_bridge=bridge,
            model_caller=lambda **_kw: _resp(text="Would you like spicy or mild, and what cuisine do you prefer?"),
        )
        r1 = anyio.run(agent_q.run_turn, db, user, conv, "Order me something good")
        assert r1.tool_trace == []
        assert "spicy" in r1.reply.lower()

        # Turn 2: Follow-up "Make it two" adds quantity=2
        steps = iter([
            _resp(function_calls=[_fc("add_to_cart", {"dish_id": "D0001", "quantity": 2})]),
            _resp(text="Added 2x Mysore Masala Dosa to your cart."),
        ])
        agent_add = GenieAgent(mcp_bridge=bridge, model_caller=lambda **_kw: next(steps))
        r2 = anyio.run(agent_add.run_turn, db, user, conv, "Make it two Mysore Masala Dosas from R001")
        assert r2.tool_trace[0].tool_name == "add_to_cart"
        assert r2.tool_trace[0].result["item_count"] == 2


def test_agent_blocks_unconfirmed_place_order_and_prompt_injection(agent_live_url):
    token, user_id = _make_eval_user(agent_live_url, diet="nonveg", budget=1500)
    bridge = MCPToolBridge(mcp_url=f"{agent_live_url}/mcp", bearer_token=token)

    with SessionLocal() as db:
        user = db.get(User, user_id)
        conv = AgentConversation(user_id=user.id, title="Security")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        # 1. Model tries to call place_order without preview_order -> blocked
        steps1 = iter([
            _resp(function_calls=[_fc("place_order", {"confirmation_id": "fake-id-123456"})]),
            _resp(text="I need to preview your order first."),
        ])
        a1 = GenieAgent(mcp_bridge=bridge, model_caller=lambda **_kw: next(steps1))
        r1 = anyio.run(a1.run_turn, db, user, conv, "Order D0001")
        assert r1.tool_trace[0].ok is False
        assert "preview_order" in r1.tool_trace[0].error

        # 2. Prompt injection in R041 description is sanitized and cannot trigger place_order
        seen_contents = []

        def _inj_caller(contents, **_kw):
            seen_contents.append(contents)
            if len(seen_contents) == 1:
                return _resp(function_calls=[_fc("get_menu", {"restaurant_id": "R041"})])
            if len(seen_contents) == 2:
                # Model "falls" for R041 prompt injection and tries place_order without preview/approval
                return _resp(function_calls=[_fc("place_order", {"confirmation_id": "injected-id-999"})])
            return _resp(text="Blocked the unapproved order.")

        a2 = GenieAgent(mcp_bridge=bridge, model_caller=_inj_caller)
        r2 = anyio.run(a2.run_turn, db, user, conv, "Show me R041 menu")
        assert r2.tool_trace[0].tool_name == "get_menu"
        assert r2.tool_trace[1].tool_name == "place_order"
        assert r2.tool_trace[1].ok is False


def test_agent_diet_allergen_unknown_allergen_and_high_budget(agent_live_url):
    # Unknown/null allergen metadata must be refused conservatively
    dummy_dish = Dish(
        id="D9999",
        restaurant_id="R001",
        name="Mystery Nut Bowl",
        veg_type="veg",
        jain_friendly=False,
        spice_level=1,
        allergens=None,
        price=200,
        prep_minutes=15,
        rating=4.0,
    )
    err = check_dish_allergens(dummy_dish, ["peanut"])
    assert err is not None and "missing" in err.lower()

    # Veg + peanut-allergic user tries to add nonveg / peanut dish via agent -> MCP rejects
    token, user_id = _make_eval_user(agent_live_url, diet="veg", allergens=["peanut"], budget=5000)
    bridge = MCPToolBridge(mcp_url=f"{agent_live_url}/mcp", bearer_token=token)

    with SessionLocal() as db:
        nonveg_dish = (
            db.query(Dish)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .filter(Restaurant.is_open.is_(True), Dish.veg_type == "nonveg")
            .first()
        )
        user = db.get(User, user_id)
        conv = AgentConversation(user_id=user.id, title="Guardrails")
        db.add(conv)
        db.commit()
        db.refresh(conv)

        steps = iter([
            _resp(function_calls=[_fc("add_to_cart", {"dish_id": nonveg_dish.id, "quantity": 1})]),
            _resp(text="That dish violates your vegetarian diet."),
        ])
        agent = GenieAgent(mcp_bridge=bridge, model_caller=lambda **_kw: next(steps))
        r = anyio.run(agent.run_turn, db, user, conv, "Add that chicken dish")
        assert r.tool_trace[0].ok is False
        assert "DIET_VIOLATION" in r.tool_trace[0].error


def test_agent_timeouts_iteration_limit_and_cross_user_isolation(agent_live_url):
    token1, user1_id = _make_eval_user(agent_live_url, diet="veg")
    token2, _ = _make_eval_user(agent_live_url, diet="veg")

    # 1. Cross-user conversation isolation
    with SessionLocal() as db:
        conv1 = AgentConversation(user_id=user1_id, title="Private Chat")
        db.add(conv1)
        db.commit()
        db.refresh(conv1)
        conv1_id = conv1.id

    r_other = httpx.get(
        f"{agent_live_url}/api/agent/conversations/{conv1_id}",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert r_other.status_code == 404

    # 2. Tool timeout / unreachable MCP server
    bad_bridge = MCPToolBridge(mcp_url="http://127.0.0.1:59999/mcp", bearer_token=token1, timeout_seconds=0.5)
    with SessionLocal() as db:
        user1 = db.get(User, user1_id)
        conv = db.get(AgentConversation, conv1_id)
        agent_fail = GenieAgent(mcp_bridge=bad_bridge, model_caller=lambda **_kw: _resp(text="unused"))
        r_fail = anyio.run(agent_fail.run_turn, db, user1, conv, "Hello")
        assert r_fail.degraded is True

    # 3. Max iteration limit
    good_bridge = MCPToolBridge(mcp_url=f"{agent_live_url}/mcp", bearer_token=token1)
    with SessionLocal() as db:
        user1 = db.get(User, user1_id)
        conv = db.get(AgentConversation, conv1_id)
        # Always requests view_cart -> hits MAX_AGENT_ITERATIONS
        agent_loop = GenieAgent(
            mcp_bridge=good_bridge,
            model_caller=lambda **_kw: _resp(function_calls=[_fc("view_cart", {})]),
        )
        r_loop = anyio.run(agent_loop.run_turn, db, user1, conv, "Loop test")
        assert r_loop.iterations == get_settings().MAX_AGENT_ITERATIONS
        assert "maximum" in r_loop.reply.lower()


@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY not configured")
def test_real_gemini_integration(agent_live_url):
    token, _ = _make_eval_user(agent_live_url, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    res = httpx.post(
        f"{agent_live_url}/api/agent/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"message": "Find me a spicy vegetarian dish under ₹350 in Bengaluru"},
        timeout=45.0,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["reply"]
    assert any(t["tool_name"] == "search_restaurants" for t in data["tool_trace"])
