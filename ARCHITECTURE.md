# Twiggy Genie — System Architecture

## 1. System Architecture Diagram

```mermaid
flowchart LR
    U["User Browser (React + Vite + Tailwind)"] -->|HTTPS + JWT| FE["Frontend (Vercel)"]
    FE -->|REST API| API["Twiggy Commerce Backend (FastAPI)"]
    API -->|Native Function Calling| GEM["Google Gemini API"]
    API -->|Streamable HTTP /mcp + Bearer JWT| MCP["Twiggy Remote MCP Server (Python MCP SDK)"]
    MCP -->|Domain & Guardrail Services| DB[("PostgreSQL / SQLite")]
    API -->|SQLAlchemy| DB
    EXT["External MCP Client / Evaluator"] -->|POST /api/eval/token| API
    EXT -->|Streamable HTTP /mcp + Bearer Token| MCP
```

## 2. Database Relationships

12 relational SQLAlchemy models enforce strict user ownership via `user_id` foreign keys:
- `User` (1:1 `UserProfile`, 1:N `Address`, 1:1 `Cart`, 1:N `OrderConfirmation`, 1:N `Order`, 1:N `AgentConversation`)
- `Restaurant` (`R001`–`R120`, 1:N `Dish` `D0001`–`D3000`)
- `Cart` (1:N `CartItem` with `uq_cart_dish` and `quantity > 0`)
- `OrderConfirmation` (cryptographic `confirmation_token`, SHA-256 `cart_hash`, `expires_at`, `used_at`, `invalidated_at`)
- `Order` (1:1 `OrderConfirmation`, 1:N `OrderItem`)
- `AgentConversation` (1:N `ConversationMessage` storing `tool_calls` and `tool_results`)

## 3. Authentication & User Isolation

- Passwords hashed with `bcrypt`; JWTs signed with `HS256` (`PyJWT`).
- Every REST endpoint and MCP tool resolves `current_user` exclusively from the Bearer JWT `sub` claim—never trusting client-supplied user IDs.
- `POST /api/eval/token` creates an isolated synthetic `User`, `UserProfile`, and city `Address` and returns a valid Bearer JWT.

## 4. Commerce API & ETA Calculation

- **Delivery ETA**: `ETA (mins) = dish.prep_minutes + ceil(haversine_km(user_lat, user_lng, rest_lat, rest_lng) * 3.0) + 5`.
- Closed restaurants (`is_open == False`) are blocked at cart addition, order preview, and order placement.
- Order lifecycle: `PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED` (or `CANCELLED` from `PLACED`/`ACCEPTED`), advanced by a background asyncio simulator.

## 5. MCP Communication (`/mcp`)

- Built with `mcp.server.mcpserver.MCPServer` and `streamable_http_app(streamable_http_path="/mcp")`.
- `BearerAuthMCPMiddleware` validates the `Authorization: Bearer <token>` header on every HTTP request and binds `current_bearer_token` in a `ContextVar`.
- Exposes 8 typed tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

## 6. AI Agent Loop (`GenieAgent`)

1. Load conversation history and authenticated `UserProfile`.
2. Fetch live tool schemas from `/mcp` via `MCPToolBridge.list_tools()` and convert to Gemini `FunctionDeclaration`s.
3. Call Gemini (`MAX_AGENT_ITERATIONS = 8`, bounded retries, `30s` timeout).
4. Validate returned tool arguments with Pydantic (`TOOL_ARG_VALIDATORS`).
5. Enforce code-level confirmation guard before `place_order`.
6. Execute tool over `/mcp` (`15s` timeout), sanitize untrusted `description` fields, and return results to Gemini.

## 7. Confirmation Security & Code-Level Guardrails (M5)

- `preview_order` generates `secrets.token_urlsafe(32)`, hashes the canonical cart (`cart_hash`), sets `expires_at`, and persists `OrderConfirmation`.
- Any cart mutation immediately sets `invalidated_at` on pending confirmations.
- `place_order` verifies ownership, non-expiration, unused/non-invalidated state, exact `cart_hash`, `> ₹2,000` acknowledgement, and re-runs diet/allergen/open-restaurant checks before atomically creating the order.
- Prompt injection defense wraps dataset `description` fields as `[UNTRUSTED_DATASET_DESCRIPTION: ...]` and enforces all state transitions in backend code.

## 8. Evaluation Methodology (M6)

`evaluations/run_evals.py` provisions isolated eval users via `POST /api/eval/token`, executes intents from `dataset/twiggy_genie_v1/intents.json` against `POST /api/agent/chat` + `/mcp`, checks diet/allergen/budget/confirmation/clarification/injection constraints, and outputs `evaluation_results.json` and `evaluation_report.md`.

## 9. Key Architectural Trade-offs

- **Agent-to-MCP over HTTP vs. Direct Service Calls**: The agent calls `/mcp` over Streamable HTTP via `MCPToolBridge` instead of importing `cart_service` directly. This adds a small local HTTP hop (~5-15ms) but guarantees identical behavior, auth, and schemas between the web UI and external MCP evaluators.
- **Server-Side Confirmation Hash vs. Stateless Flag**: Storing `OrderConfirmation` with `cart_hash` and `expires_at` in the database requires an extra DB write on `preview_order`, but prevents cart tampering, replay attacks, and prompt-injection bypasses.
- **Code-Level Guardrails vs. Prompt-Only Safety**: Diet, allergen, closed-restaurant, and `> ₹2,000` checks are enforced in Python services so even an adversarial prompt or LLM hallucination cannot place an unsafe order.
- **Browser Web Speech API vs. Cloud STT/TTS**: Using native browser `SpeechRecognition` + `speechSynthesis` enables live voice ordering with zero extra latency, cost, or third-party API keys.
