import contextvars
import sys
from pathlib import Path

from jwt import PyJWTError
from sqlalchemy.orm import Session

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import decode_access_token  # noqa: E402
from app.models.user import User  # noqa: E402

# ContextVar holding the verified Bearer token for the current MCP HTTP request
current_bearer_token: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_bearer_token", default=None
)


class MCPAuthError(PermissionError):
    pass


def authenticate_bearer_token(auth_header: str | None) -> str:
    if not auth_header or not auth_header.lower().startswith("bearer "):
        raise MCPAuthError("Missing or invalid Authorization Bearer token.")
    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        raise MCPAuthError("Empty Bearer token.")
    try:
        payload = decode_access_token(token)
        if not payload.get("sub"):
            raise MCPAuthError("Invalid token payload: missing subject.")
    except PyJWTError as exc:
        raise MCPAuthError("Invalid or expired Bearer token.") from exc
    return token


def get_authenticated_user(db: Session) -> User:
    token = current_bearer_token.get()
    if not token:
        raise MCPAuthError("Unauthenticated MCP request: missing Bearer token.")
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            raise MCPAuthError("Invalid token payload.")
    except PyJWTError as exc:
        raise MCPAuthError("Invalid or expired Bearer token.") from exc

    user = db.get(User, user_id)
    if not user:
        raise MCPAuthError("Authenticated user not found.")
    return user
