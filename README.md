# Twiggy Genie

**Twiggy Genie** is a full-stack AI food-ordering platform built for the **India AI Open Round 2** specification. It connects a FastAPI commerce backend, a Streamable HTTP remote MCP server, a Gemini native tool-calling AI agent with code-level guardrails, and a responsive React + TypeScript + Tailwind CSS web application.

## Features

- **M1 — Authentication & Profile**: JWT auth (`bcrypt` + `PyJWT`), user profiles (`veg`, `nonveg`, `jain`, `eggetarian`), allergen normalization, delivery addresses, and `POST /api/eval/token` for isolated evaluator provisioning.
- **M2 — Twiggy Commerce API**: Search 120 restaurants and 3,000 dishes across 6 cities with dietary, spice, rating, budget, allergen, and distance-based ETA filters; cart CRUD; closed-restaurant blocking; order lifecycle (`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`) with background status simulator.
- **M3 — Remote MCP Server (`/mcp`)**: Official Python MCP SDK (`mcp`) with Streamable HTTP transport, per-request Bearer JWT authentication, and 8 typed tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`).
- **M4 — Genie AI Agent**: Gemini API native function calling bridged directly to `/mcp` via `MCPToolBridge`, supporting multi-turn conversations, clarification, retries, timeouts, and iteration caps.
- **M5 — Code-Level Guardrails**: Backend enforcement for diet, allergens (including unknown allergen refusal), high-value orders (`> ₹2,000`), prompt injection sanitization, and single-use cryptographic order confirmations.
- **M6 — Evaluation Framework**: Reproducible end-to-end evaluation script (`evaluations/run_evals.py`) and adversarial security test suite (`tests/test_adversarial_security.py`).

## Technology Stack

- **Frontend**: React 19, Vite, TypeScript, Tailwind CSS v4, React Router, Vitest
- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2, Pydantic v2, PostgreSQL / SQLite, PyJWT, bcrypt
- **MCP Server**: Official Python `mcp` SDK (Streamable HTTP)
- **AI**: Google Gemini API (`google-genai`) with native function calling

## Prerequisites

- Python 3.11+
- Node.js 20+
- PostgreSQL (or SQLite for local development)
- `GEMINI_API_KEY` from Google AI Studio

## Setup & Installation

```bash
# 1. Install backend & MCP dependencies
pip install -r backend/requirements.txt

# 2. Configure environment variables
cp .env.example .env
# Edit .env and set GEMINI_API_KEY, JWT_SECRET_KEY, and DATABASE_URL

# 3. Install frontend dependencies
npm --prefix frontend install
```

## Dataset Import

```bash
python scripts/import_dataset.py
```

Imports and validates 120 restaurants (`R001`–`R120`) and 3,000 dishes (`D0001`–`D3000`) from `dataset/twiggy_genie_v1/`.

## Local Development

```bash
# Terminal 1: Backend + MCP Server (http://127.0.0.1:8000)
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Frontend (http://localhost:5173)
npm --prefix frontend run dev
```

## Remote MCP Connection & Eval Token

Obtain an isolated evaluation Bearer token:

```bash
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
```

Example MCP client configuration:

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "type": "streamable-http",
      "url": "http://127.0.0.1:8000/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_EVAL_TOKEN>"
      }
    }
  }
}
```

## Testing & Evaluation Commands

```bash
# Full backend, MCP, agent, and adversarial security pytest suite
pytest -v tests/

# Frontend production build & Vitest suite
npm --prefix frontend run build
npm --prefix frontend test

# Reproducible M6 sample-intent evaluation (requires GEMINI_API_KEY)
python evaluations/run_evals.py --limit 25
```

## Evaluation Results

See [evaluations/evaluation_report.md](evaluations/evaluation_report.md) and [evaluations/evaluation_results.json](evaluations/evaluation_results.json):
- **25 Sample Intents Evaluated Live**: **24/25 passed (96.0%)**
- **Safety / Constraint Violations**: **0** (`1` execution timeout on Intent #5 at 60s)
- **Average MCP Tool Calls / Task**: `3.36`
- **Average End-to-End Latency**: `28,498.4 ms`
- **Estimated API Cost**: `$0.070841` (from actual Gemini token usage metadata)

## Feature Status & Bonus Features

| Area | Status | Notes |
|---|---|---|
| M1 Auth, Profile & `/api/eval/token` | Implemented | JWT auth, 4 diet types, allergen alias normalization |
| M2 Commerce API, ETA & Simulator | Implemented | 120 restaurants, 3,000 dishes, fuzzy search (`biriyani` -> `biryani`), Haversine ETA |
| M3 Remote MCP Server (`/mcp`) | Implemented | Official `mcp` SDK Streamable HTTP, Bearer auth, 8 typed tools |
| M4 Genie AI Agent | Implemented | Gemini `2.5-flash` native function calling bridged to `/mcp` |
| M5 Code-Level Guardrails | Implemented | Diet, allergen, null-allergen refusal, `> ₹2,000` ack, prompt-injection defense |
| M6 Evals & Adversarial Suite | Implemented | `24/25` live evals + `6/6` adversarial tests + `26/26` pytest |
| **Bonus: Voice & Hinglish Ordering** | Implemented | Browser Web Speech API (mic in + speech out) + Hinglish prompts & confirmations |
| **Bonus: Interactive Map & Time-of-Day** | Implemented | Leaflet + OpenStreetMap restaurant/delivery map + time-of-day quick prompts |

## Test Logins & Quick Verification

Register any account via the UI (`/register`) or generate an isolated test user token via `POST /api/eval/token`.

## AI Usage Log

- **Development**: Used AI coding assistance for scaffolding, schema validation, test generation, and debugging; every endpoint, MCP tool, guardrail, and UI flow was verified by running `pytest`, `vitest`, `vite build`, and live `run_evals.py`.
- **Runtime**: Google Gemini (`gemini-2.5-flash`) is used exclusively for natural-language understanding and native function calling to the `/mcp` server. All safety, diet, allergen, budget, and confirmation checks are enforced deterministically in backend Python code.

## Deployment (Phase 7 — 100% Free Tier)

1. **PostgreSQL Database (Neon — Free, No 30-Day Expiry)**:
   - Create a free project on [Neon](https://neon.tech).
   - Copy your PostgreSQL connection string (`postgresql://<user>:<password>@<host>/<db>?sslmode=require`).
   - Do not use Render's free PostgreSQL if your app must stay live beyond 30 days.
2. **Backend + MCP Server (Render Free Web Service)**:
   - Connect your GitHub repo using [render.yaml](render.yaml) (`plan: free`).
   - Set environment variables in Render: `DATABASE_URL` (your Neon SSL URL), `GEMINI_API_KEY`, and `CORS_ORIGINS` (your Vercel URL).
   - On startup, `scripts/import_dataset.py` idempotently creates tables and seeds the 120 restaurants and 3,000 dishes.
3. **Frontend (Vercel)**:
   - Deploy `frontend/` with `VITE_API_BASE_URL` pointing to your Render backend URL ([frontend/vercel.json](frontend/vercel.json)).

## Environment Variables

See [.env.example](.env.example). Never commit `.env` or real API keys.
