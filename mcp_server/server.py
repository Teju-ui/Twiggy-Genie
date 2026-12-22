import json
from starlette.types import ASGIApp, Receive, Scope, Send

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from mcp_server.auth.bearer import (
    MCPAuthError,
    authenticate_bearer_token,
    current_bearer_token,
)
from mcp_server.tools.commerce_tools import register_commerce_tools


class BearerAuthMCPMiddleware:
    """ASGI middleware enforcing Bearer JWT authentication on /mcp."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        auth_header = headers.get("authorization")

        try:
            token = authenticate_bearer_token(auth_header)
        except MCPAuthError as exc:
            body = json.dumps({"error": "unauthorized", "detail": str(exc)}).encode("utf-8")
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                        (b"www-authenticate", b"Bearer"),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        ctx_token = current_bearer_token.set(token)
        try:
            await self.app(scope, receive, send)
        finally:
            current_bearer_token.reset(ctx_token)


def create_mcp_server() -> MCPServer:
    mcp = MCPServer(
        name="twiggy-genie-mcp",
        title="Twiggy Genie MCP Server",
        description="Remote MCP server for Twiggy Genie AI food ordering.",
        version="1.0.0",
    )
    register_commerce_tools(mcp)
    return mcp


mcp_server = create_mcp_server()


def create_mcp_asgi_app(stateless_http: bool = False) -> ASGIApp:
    starlette_app = mcp_server.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=stateless_http,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    return BearerAuthMCPMiddleware(starlette_app)


app = create_mcp_asgi_app()
