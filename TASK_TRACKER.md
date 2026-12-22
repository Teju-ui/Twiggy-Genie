# Twiggy Genie — Task Tracker

## Phase 1: Dataset Inspection, Planning & Structure
- [x] Inspect workspace and toolchain (`Python 3.13.1`, `Node v25.8.1`, `npm 11.11.0`, `git 2.53.0`)
- [x] Download and extract supplied Twiggy dataset ZIP (`dataset/twiggy_genie_v1/` — 120 restaurants, 3,000 dishes, 40 sample intents)
- [x] Create initial project directory structure
- [x] Create `IMPLEMENTATION_PLAN.md`
- [x] Create `TASK_TRACKER.md`
- [x] Create `ARCHITECTURE.md` (draft)
- [x] Write & run reproducible `scripts/import_dataset.py` and validate all dataset fields
- [ ] Review implementation plan with user and begin Phase 2

## Phase 2: Backend, Auth (M1) & Commerce API (M2)
- [x] Set up FastAPI app, SQLAlchemy models, `.env.example`, `.gitignore`
- [x] Implement M1: Register, Login, Password hashing, JWT, Profile, Address
- [x] Implement `POST /api/eval/token`
- [x] Implement M2: Restaurant/Dish search & filters, Menu, ETA calculation
- [x] Implement Cart CRUD & Closed-restaurant checks
- [x] Implement Order Preview, Place Order, Track Order, Cancel Order & Status Simulator
- [x] Run Phase 2 pytest suite (`12 passed` including full acceptance checks)

## Phase 3: Remote MCP Server (M3)
- [x] Implement Streamable HTTP `/mcp` server using official Python MCP SDK (`mcp 2.4.0`)
- [x] Implement Bearer-token auth middleware & user isolation
- [x] Implement all 8 typed MCP tools (`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`)
- [x] Implement cryptographic confirmation ID, snapshot hashing, expiration & single-use consumption
- [x] Test with real MCP client (`mcp.client.streamable_http` + `ClientSession`) & pytest (`14 passed`)

## Phase 4: Genie AI Agent (M4) & Guardrails (M5)
- [x] Implement Gemini native function/tool calling loop with iteration cap, timeouts & retries (`backend/app/services/agent_service.py`)
- [x] Connect agent loop to the 8 MCP tools via Streamable HTTP (`backend/app/services/mcp_client.py`)
- [x] Implement multi-turn conversation persistence & cart-change confirmation invalidation (`backend/app/api/agent.py`)
- [x] Implement M5 code-level guardrails (Diet, Allergen, Budget > ₹2,000, Prompt Injection defense)
- [x] Test Phase 4 & 5 with pytest (`19 passed, 1 skipped` — `test_real_gemini_integration` skipped without `GEMINI_API_KEY`)

## Phase 5: Frontend Web Application
- [x] Initialize React + Vite + TypeScript + Tailwind CSS app (`frontend/`)
- [x] Build Landing Page & Auth (Sign up / Login / Logout / Protected routes)
- [x] Build User Profile & Address management (`ProfilePage.tsx`)
- [x] Build Genie Chat Dashboard (history, suggested prompts, visible MCP tool-call trace)
- [x] Build Live Cart Panel, Order Confirmation preview, and Order Tracking timeline
- [x] Connect all screens to real backend APIs and verify build (`vite build`) & tests (`vitest`)

## Phase 6: Evaluation Framework (M6), Full Testing & Docs
- [x] Implement `evaluations/run_evals.py` (>= 25 of 40 sample intents)
- [x] Implement adversarial test suite (`tests/test_adversarial_security.py`)
- [x] Generate machine-readable JSON & Markdown evaluation reports (`evaluations/evaluation_results.json`, `evaluations/evaluation_report.md` — `24/25` passed, `96.0%`)
- [x] Run full pytest & frontend suites and fix any failures
- [x] Finalize `README.md`, `ARCHITECTURE.md`, `render.yaml`, and `frontend/vercel.json`

## Phase 7: Deployment & Live Verification
- [x] Verify `render.yaml`, `frontend/vercel.json`, PostgreSQL URL handling, `$PORT` MCP URL, and production CORS (`CORS_ORIGIN_REGEX`)
- [x] Initialize Git repository and verify `.gitignore` excludes `.env`, `*.db`, `node_modules/`, `frontend/dist/`
- [ ] **PENDING USER ACTION**: Push repository to GitHub, connect Render Blueprint (`render.yaml`) with `GEMINI_API_KEY`, and deploy `frontend/` to Vercel with `VITE_API_BASE_URL`
- [ ] Verify live public endpoints, `/api/eval/token`, `/mcp`, and full UI ordering flow
- [x] Run `python evaluations/run_evals.py --limit 25` with `GEMINI_API_KEY` configured (`24/25` passed, `0` safety violations)
