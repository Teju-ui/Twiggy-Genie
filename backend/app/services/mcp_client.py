import json
import logging
import time
from typing import Any

import anyio
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

logger = logging.getLogger("twiggy_genie.mcp_client")


class MCPToolBridge:
    """Connects the AI agent to the remote Streamable HTTP MCP server using the user's Bearer token."""

    def __init__(self, mcp_url: str, bearer_token: str, timeout_seconds: float = 15.0) -> None:
        self.mcp_url = mcp_url
        self.bearer_token = bearer_token
        self.timeout_seconds = timeout_seconds

    async def list_tools(self) -> list[dict[str, Any]]:
        headers = {"Authorization": f"Bearer {self.bearer_token}"}
        async with httpx.AsyncClient(headers=headers, timeout=self.timeout_seconds) as http_client:
            async with streamable_http_client(self.mcp_url, http_client=http_client) as (
                read_stream,
                write_stream,
            ):
                async with ClientSession(read_stream, write_stream) as session:
                    with anyio.fail_after(self.timeout_seconds):
                        await session.initialize()
                        result = await session.list_tools()
                    return [
                        {
                            "name": t.name,
                            "description": t.description or "",
                            "input_schema": t.input_schema or {"type": "object", "properties": {}},
                        }
                        for t in result.tools
                    ]

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        started = time.perf_counter()
        headers = {"Authorization": f"Bearer {self.bearer_token}"}
        try:
            async with httpx.AsyncClient(headers=headers, timeout=self.timeout_seconds) as http_client:
                async with streamable_http_client(self.mcp_url, http_client=http_client) as (
                    read_stream,
                    write_stream,
                ):
                    async with ClientSession(read_stream, write_stream) as session:
                        with anyio.fail_after(self.timeout_seconds):
                            await session.initialize()
                            res = await session.call_tool(tool_name, arguments)

            duration_ms = int((time.perf_counter() - started) * 1000)
            raw_text = ""
            if res.content:
                raw_text = getattr(res.content[0], "text", "") or ""

            if res.is_error:
                return {
                    "ok": False,
                    "error": raw_text or f"MCP tool '{tool_name}' returned an error.",
                    "data": None,
                    "duration_ms": duration_ms,
                }

            parsed: Any
            try:
                parsed = json.loads(raw_text) if raw_text else {}
            except json.JSONDecodeError:
                parsed = {"raw": raw_text}

            return {
                "ok": True,
                "data": parsed,
                "error": None,
                "duration_ms": duration_ms,
            }
        except TimeoutError:
            duration_ms = int((time.perf_counter() - started) * 1000)
            logger.warning("MCP tool '%s' timed out after %.1fs", tool_name, self.timeout_seconds)
            return {
                "ok": False,
                "error": f"Tool '{tool_name}' timed out after {self.timeout_seconds}s.",
                "data": None,
                "duration_ms": duration_ms,
            }
        except Exception as exc:
            duration_ms = int((time.perf_counter() - started) * 1000)
            logger.warning("MCP tool '%s' failed: %s", tool_name, type(exc).__name__)
            return {
                "ok": False,
                "error": f"MCP tool '{tool_name}' failed: {exc}",
                "data": None,
                "duration_ms": duration_ms,
            }
