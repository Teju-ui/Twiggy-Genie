import json
import socket
import threading
import time

import anyio
import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.main import create_app


def _get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def live_server_url():
    port = _get_free_port()
    app = create_app()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        raise RuntimeError("Live test server failed to start")

    yield base_url
    server.should_exit = True
    thread.join(timeout=5)


def test_mcp_requires_bearer_auth(live_server_url):
    res_no_auth = httpx.post(f"{live_server_url}/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert res_no_auth.status_code == 401

    res_bad_auth = httpx.post(
        f"{live_server_url}/mcp",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert res_bad_auth.status_code == 401


def test_mcp_streamable_http_all_eight_tools(live_server_url):
    token_res = httpx.post(
        f"{live_server_url}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 1000},
    )
    assert token_res.status_code == 201
    token = token_res.json()["token"]

    other_token = httpx.post(
        f"{live_server_url}/api/eval/token",
        json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 1000},
    ).json()["token"]

    async def _run_mcp_flow():
        async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}) as http_client:
            async with streamable_http_client(
                f"{live_server_url}/mcp", http_client=http_client
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()

                    tools_resp = await session.list_tools()
                    tool_names = {t.name for t in tools_resp.tools}
                    assert tool_names == {
                        "search_restaurants",
                        "get_menu",
                        "add_to_cart",
                        "view_cart",
                        "preview_order",
                        "place_order",
                        "track_order",
                        "cancel_order",
                    }

                    # 1. search_restaurants
                    search_res = await session.call_tool(
                        "search_restaurants",
                        {"city": "Bengaluru", "max_price": 400, "limit": 5},
                    )
                    assert not search_res.is_error
                    search_data = json.loads(search_res.content[0].text)
                    assert search_data["total_found"] > 0

                    # 2. get_menu on R001
                    menu_res = await session.call_tool("get_menu", {"restaurant_id": "R001"})
                    assert not menu_res.is_error
                    menu_data = json.loads(menu_res.content[0].text)
                    assert menu_data["restaurant"]["id"] == "R001"
                    assert menu_data["total_dishes"] == 25

                    # 3. add_to_cart with D0001 (veg, no allergens)
                    add_res = await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1})
                    assert not add_res.is_error
                    cart_data = json.loads(add_res.content[0].text)
                    assert cart_data["item_count"] == 1

                    # 4. view_cart
                    view_res = await session.call_tool("view_cart", {})
                    assert not view_res.is_error
                    assert json.loads(view_res.content[0].text)["restaurant_id"] == "R001"

                    # 5. preview_order
                    prev_res = await session.call_tool("preview_order", {})
                    assert not prev_res.is_error
                    prev_data = json.loads(prev_res.content[0].text)
                    conf_id = prev_data["confirmation_id"]
                    assert conf_id

                    # 6. place_order
                    place_res = await session.call_tool("place_order", {"confirmation_id": conf_id})
                    assert not place_res.is_error
                    order_data = json.loads(place_res.content[0].text)
                    order_id = order_data["order_id"]
                    assert order_data["status"] == "PLACED"

                    # 7. track_order
                    track_res = await session.call_tool("track_order", {"order_id": order_id})
                    assert not track_res.is_error
                    assert json.loads(track_res.content[0].text)["order_id"] == order_id

                    # 8. cancel_order
                    cancel_res = await session.call_tool("cancel_order", {"order_id": order_id})
                    assert not cancel_res.is_error
                    assert json.loads(cancel_res.content[0].text)["status"] == "CANCELLED"

                    return order_id

    order_id = anyio.run(_run_mcp_flow)

    # Verify cross-user isolation over MCP: other_token cannot track user 1's order
    async def _check_isolation():
        async with httpx.AsyncClient(headers={"Authorization": f"Bearer {other_token}"}) as http_client:
            async with streamable_http_client(
                f"{live_server_url}/mcp", http_client=http_client
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    res = await session.call_tool("track_order", {"order_id": order_id})
                    assert res.is_error

    anyio.run(_check_isolation)
