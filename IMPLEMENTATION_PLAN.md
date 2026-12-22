# Twiggy Genie — Implementation Plan

> **Status:** Phase 1 (Dataset Inspected & Imported) — **120 restaurants**, **3,000 dishes**, and **40 sample intents** extracted from `dataset/twiggy_genie_v1/` and verified via `scripts/import_dataset.py`.

## 1. Project Overview

**Twiggy Genie** is a production-minded AI food-ordering platform built for the India AI Open Round 2 specification. It consists of three connected components:

1. **Twiggy Commerce Backend** (`backend/`): FastAPI + SQLAlchemy + PostgreSQL + JWT authentication.
2. **Twiggy Remote MCP Server** (`mcp_server/`): Official Python MCP SDK with Streamable HTTP transport at `/mcp` and per-user Bearer-token authentication.
3. **Genie AI Web Application** (`frontend/`): React + Vite + TypeScript + Tailwind CSS responsive UI powered by Gemini API native tool calling via an explicit agent orchestration loop.

---

## 2. Proposed Database Schema (PostgreSQL + SQLAlchemy)

All carts, orders, confirmations, and agent conversations belong to exactly one authenticated `User`.

| Model | Key Fields | Relationships & Constraints |
|---|---|---|
| `User` | `id` (UUID PK), `email` (unique, indexed), `password_hash`, `is_eval_user`, `created_at` | 1:1 `UserProfile`, 1:N `Address`, `Cart`, `Order`, `OrderConfirmation`, `AgentConversation` |
| `UserProfile` | `id`, `user_id` (FK unique), `full_name`, `diet` (`veg` \| `nonveg` \| `jain` \| `eggetarian`), `allergens` (JSONB/ARRAY), `default_budget` (Numeric), `preferred_city`, `updated_at` | Belongs to `User` |
| `Address` | `id`, `user_id` (FK), `label`, `line1`, `city`, `pincode`, `latitude`, `longitude`, `is_default` | Belongs to `User` |
| `Restaurant` | `id` (String(16) PK: `R001`..`R120`), `name`, `city` (indexed), `cuisine` (indexed), `description`, `lat`, `lng`, `rating` (indexed), `open_hours`, `is_open` (bool, indexed), `price_band` (1..4) | 1:N `Dish` |
| `Dish` | `id` (String(16) PK: `D0001`..`D3000`), `restaurant_id` (FK), `name`, `veg_type` (`veg` \| `egg` \| `nonveg`), `jain_friendly` (bool), `spice_level` (0..5), `allergens` (JSON), `price` (Numeric), `prep_minutes` (int), `rating`, `is_available` (bool) | Belongs to `Restaurant`; indexed on `restaurant_id`, `veg_type`, `jain_friendly`, `spice_level`, `price` |
| `Cart` | `id`, `user_id` (FK unique for active cart or 1:1), `restaurant_id` (FK nullable), `updated_at` | Belongs to `User`; 1:N `CartItem` |
| `CartItem` | `id`, `cart_id` (FK), `dish_id` (FK), `quantity` (Check > 0), `unit_price` | Belongs to `Cart` & `Dish`; unique `(cart_id, dish_id)` |
| `OrderConfirmation` | `id`, `confirmation_token` (cryptographically random, unique, indexed), `user_id` (FK), `cart_snapshot` (JSONB), `cart_hash` (SHA-256), `total_amount` (Numeric), `requires_high_value_ack` (bool), `expires_at` (indexed), `used_at` (nullable), `created_at` | Belongs to `User`; single-use & time-bounded |
| `Order` | `id`, `user_id` (FK), `restaurant_id` (FK), `confirmation_id` (FK unique), `status` (`PLACED` \| `ACCEPTED` \| `PREPARING` \| `OUT_FOR_DELIVERY` \| `DELIVERED` \| `CANCELLED`), `total_amount`, `delivery_eta_mins`, `delivery_address_snapshot` (JSONB), `created_at`, `updated_at` | Belongs to `User` & `Restaurant`; 1:N `OrderItem` |
| `OrderItem` | `id`, `order_id` (FK), `dish_id` (FK), `dish_name`, `quantity`, `unit_price` | Belongs to `Order` |
| `AgentConversation` | `id`, `user_id` (FK), `title`, `created_at`, `updated_at` | Belongs to `User`; 1:N `ConversationMessage` |
| `ConversationMessage` | `id`, `conversation_id` (FK), `role` (`user` \| `assistant` \| `tool`), `content`, `tool_calls` (JSONB), `tool_results` (JSONB), `created_at` | Belongs to `AgentConversation` |

*(Exact column types/mappings will be verified against the supplied dataset README & field definitions once extracted.)*

---

## 3. Core Functional & Security Design

### M1: Authentication & Profile
- JWT access tokens (`HS256` with `JWT_SECRET_KEY`), `bcrypt`/`argon2` password hashing.
- Ownership enforced on all endpoints via `current_user` from JWT — never trusting a frontend-supplied `user_id`.
- **`POST /api/eval/token`**: Validates `diet` (`veg`, `jain`, `eggetarian`, `nonveg`), `allergens`, `city`, `budget`; creates an isolated test `User` + `UserProfile` + default `Address` in the city; returns `{"token": "..."}` usable directly as the Bearer token for `/mcp`.

### M2: Twiggy Commerce API
- Search & filter by `city`, `cuisine`, `is_veg`, `max_price`/`budget`, `min_rating`, `spice_level`, `is_jain_friendly`, `exclude_allergens`, and `max_eta_mins`.
- **Delivery ETA Formula**: `ETA (mins) = dish_prep_time_mins + ceil(haversine_distance_km(user_lat, user_lon, restaurant_lat, restaurant_lon) * travel_mins_per_km) + dispatch_buffer_mins`.
- Closed restaurants (`is_open == False`) are rejected at cart addition, order preview, and order placement.
- Order lifecycle: `PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED` (with `CANCELLED` permitted only in valid pre-delivery states, e.g., `PLACED` and `ACCEPTED`). Background/async status simulator advances active orders on a configurable interval.

### M3: Remote MCP Server (`/mcp`)
- Official Python `mcp` SDK with Streamable HTTP transport mounted at `/mcp`.
- Per-request Bearer token verification sharing the same JWT validation & user resolution as the backend.
- **8 Typed Tools**:
  1. `search_restaurants`
  2. `get_menu`
  3. `add_to_cart`
  4. `view_cart`
  5. `preview_order`
  6. `place_order`
  7. `track_order`
  8. `cancel_order`
- **Confirmation Security**: `preview_order` validates safety constraints & restaurant status, hashes the cart snapshot, generates a `secrets.token_urlsafe(32)` confirmation ID, and persists it with an expiration (`CONFIRMATION_TTL_SECONDS`, e.g., 300s). `place_order` runs inside a DB transaction, verifies ownership, non-expiration, unused status, exact cart-hash match, and re-validates all safety rules before atomically consuming the confirmation and creating the order. Any cart mutation invalidates active confirmations for that user.

### M4: Genie AI Agent
- Gemini API (`google-genai`) with native function/tool calling.
- Explicit agent loop (max iterations limit, e.g., 8; timeouts & bounded retries).
- Connects to the MCP tools using the authenticated user's token.
- Multi-turn context persisted in `AgentConversation` / `ConversationMessage`.
- Always requires `preview_order` before `place_order`, and explicit user approval (e.g., "yes") before calling `place_order`.

### M5: Code-Level Guardrails
- **Diet**: Strict server-side enforcement (`veg`, `jain`, `eggetarian`, `nonveg`).
- **Allergens**: Reject dishes containing declared allergens; if allergen metadata is missing/uncertain, refuse to mark safe and prompt user.
- **Budget**: Respect default budget; warn when exceeded; require explicit extra confirmation above ₹2,000.
- **Prompt Injection**: Restaurant/dish descriptions are treated as untrusted data; only structured tool schemas and server-side validation authorize state changes.

### M6: Evaluation & Testing
- Pytest suite covering auth, isolation, filters, ETA, cart, closed restaurants, lifecycle, all 8 MCP tools, confirmation security, guardrails, and multi-turn agent behavior.
- Evaluation runner (`evaluations/run_evals.py`) executing >= 25 of the 40 supplied sample intents + adversarial suite, outputting JSON and Markdown reports.

---

## 4. Development Phases

| Phase | Scope | Exit Criteria |
|---|---|---|
| **Phase 1** | Dataset inspection, implementation plan, DB schema, project structure | Dataset extracted & verified; `import_dataset.py` validated; plan approved |
| **Phase 2** | Backend core, DB models, M1 Auth & `/api/eval/token`, M2 Commerce API & ETA & simulator | Backend unit/integration tests pass |
| **Phase 3** | M3 Remote MCP Server (`/mcp`, Streamable HTTP, Bearer auth, 8 tools, confirmation security) | Verified with MCP Inspector / Python MCP client & pytest |
| **Phase 4** | M4 Genie AI Agent loop (Gemini native tool calling + MCP integration) & M5 Guardrails | Multi-turn & guardrail tests pass |
| **Phase 5** | Frontend (Landing, Auth, Profile, Genie Chat, Live Cart, Order Confirmation, Order Tracking) | End-to-end flows work against live backend |
| **Phase 6** | M6 Evaluation script (>= 25 intents + adversarial suite), full test suite, README & ARCHITECTURE | All tests pass; eval JSON & Markdown reports generated |
| **Phase 7** | Deployment (Vercel frontend, Render backend + MCP, hosted PostgreSQL) & live verification | Live URLs & `/api/eval/token` + `/mcp` verified |

---

## 5. Missing Dependencies & Credentials Needed

1. **Supplied Twiggy Dataset ZIP**: Must be placed in `c:\Users\tejut\OneDrive\Desktop\TWIGGY GENIE` (120 restaurants, 3,000 dishes, 40 sample intents).
2. **Gemini API Key** (`GEMINI_API_KEY`): Required in `.env` for Phase 4 & Phase 6 agent evaluations.
3. **PostgreSQL Connection String** (`DATABASE_URL`): Local PostgreSQL (or Docker Postgres) for local dev/testing, and hosted PostgreSQL for Phase 7 deployment.
4. **Deployment Accounts** (Phase 7): Render (backend + MCP) and Vercel (frontend).
