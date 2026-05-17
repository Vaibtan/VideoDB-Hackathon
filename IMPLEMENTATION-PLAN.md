# IMPLEMENTATION-PLAN — VeoCrew

> Tracer-bullet vertical slices (to-issues methodology, rendered as one unified checklist instead of GitHub issues). Each slice is independently shippable and thin-but-end-to-end: it touches every layer it needs and leaves the system runnable. Work top-to-bottom; later slices deepen earlier ones. Derived from `PRD.md` + `design-decisions.md`.

**Conventions**
- `[ ]` open · `[~]` in progress · `[x]` done.
- Each slice has **Goal**, **Tasks**, **Acceptance** (the demoable proof), **Deps**, and a **Status** line once touched.
- Keep commits tiny; every slice ends with the app still running.
- Stack: Python 3.12, Temporal, Redis (Streams), FastAPI, React, VideoDB SDK, Gemini API. Local: docker-compose + ngrok, uv-managed backend.

## Build status (synced 2026-05-17)

| Phase / Slice | Status |
|---|---|
| M0 0.1 Repo & tooling | done |
| M0 0.2 docker-compose infra | done (Redis on host :6380) |
| M0 0.3 Provider clients & config | done — 9 tests |
| M0 0.4 FastAPI + Redis bus + webhook | done — 5 cycles |
| M1 1.1 Temporal worker + CampaignWorkflow | done — incl. live smoke (real Temporal+Redis) |
| M1 1.2 Indexer | cycles 1–4 done; cycle 5 (gated live VideoDB smoke) pending |
| Cross-cut: Gemini model via `.env` | done — `GEMINI_MODEL_PRO`/`GEMINI_MODEL_FLASH` |
| M1 1.3 Strategist+Editor | next |
| M2+ | not started |

Backend suite: 19 passing, ruff clean, mypy `--strict` clean (23 source files). Temporal + Redis healthy locally.

---

## Phase M0 — Scaffolding & infra skeleton

### Slice 0.1 — Repo & tooling skeleton
- **Goal:** Reproducible **uv-managed** Python backend that imports VideoDB + Gemini, isolated from the frontend toolchain.
- **Tasks:**
  - [x] Monorepo split: `backend/` (Python, uv, `.venv` scoped here) + `frontend/` (React, Slice 2.5) + `infra/` + root docs.
  - [x] `backend/pyproject.toml` (Python 3.12, `[project]` deps + `[dependency-groups] dev`). Tooling: ruff + **mypy strict** + pytest config in pyproject.
  - [x] `uv venv` + `uv sync` create `backend/.venv`; no system-wide installs; `uv.lock` present (commit pending first git commit).
  - [x] `src/` layout: `backend/src/veocrew/{common,videodb_io,llm,activities,workflows,agents,api}/` + `backend/tests/` + `py.typed`.
  - [x] `backend/.env.example`; `.gitignore` (`.venv`, `.env`, caches, node).
  - [x] `tasks.ps1` runner: `setup`, `up`, `down`, `worker`, `api`, `test`, `lint`, `typecheck`, `check`, `ngrok` (via `uv run`).
- **Acceptance:** Met. Imports succeed inside `backend/.venv`; `uv run pytest` clean; layout in place (Python 3.12.8, videodb 0.4.5, temporalio 1.27).
- **Deps:** —
- **Status:** Done.

### Slice 0.2 — docker-compose infra
- **Goal:** One command brings up Temporal + Redis locally.
- **Tasks:**
  - [x] `infra/docker-compose.yml`: Temporal **dev server** (`temporalio/temporal:1.4.1`, `server start-dev`, UI on **:8233**, gRPC :7233), Redis 7.
  - [x] Healthchecks (Temporal `operator cluster health`, Redis `ping`); persistent Redis volume.
  - [x] `tasks up`/`down` wrap compose.
- **Acceptance:** Met. `tasks up` → both containers healthy, Temporal UI on `localhost:8233`, `redis-cli ping` → PONG.
- **Deps:** 0.1
- **Status:** Done. Deviation: Redis host port mapped `6380:6379` (6379 was taken by an unrelated local container); `REDIS_URL` default updated to `redis://localhost:6380/0`.

### Slice 0.3 — Provider clients & config
- **Goal:** Thin, testable wrappers for VideoDB + Gemini.
- **Tasks:**
  - [x] `common/config.py`: pydantic-settings `Settings` + cached `get_settings()` (translates `ValidationError` → `ConfigError`); `SandboxTier`. `common/errors.py`: `VeoCrewError` hierarchy (`ConfigError`/`ProviderAuthError`/`ProviderRequestError`).
  - [x] `videodb_io/client.py`: `VideoDBClient` with `Connector` Protocol seam, lazy connection, `AuthenticationError` → `ProviderAuthError`.
  - [x] `llm/gemini.py`: `LLMClient` Protocol + `GeminiLLM`; `ModelTier` (Pro/Flash) table; `complete()` / `complete_json()`; `GeminiTransport` seam; JSON-mode + malformed → `ProviderRequestError`. (Context-cache hook: seam present via transport; wiring deferred to first agent that reuses context.)
  - [x] Tests via injected fakes (not SDK patching) — integration-style per TDD skill.
- **Acceptance:** Met. 9 tests green (config ×2, videodb ×2, gemini ×5). Live VideoDB smoke folded into Slice 1.2's first real call.
- **Deps:** 0.1
- **Status:** Done (TDD, 8 cycles). Later changes: `temporal_namespace`/`temporal_task_queue` added in 1.1; `env_file` removed and infra defaults added in 1.1; per-tier Gemini models `.env`-configurable via `GEMINI_MODEL_PRO`/`GEMINI_MODEL_FLASH` (Decision #9), no longer hardcoded in `llm/gemini.py`.

### Slice 0.4 — FastAPI + Redis Streams event bus + webhook
- **Goal:** Skeleton API that can publish/stream events and receive VideoDB callbacks.
- **Tasks:**
  - [x] `api/app.py` `create_app()` factory: `GET /healthz`, `POST /campaigns`, `GET /campaigns/{id}/events` (SSE), `POST /webhooks/videodb` (202; Temporal-signal seam stub). Lazy DI of bus + launcher.
  - [x] `common/events.py`: `CampaignEvent` (pydantic), `EventBus` Protocol, `RedisEventBus` (Streams; one stream/campaign, JSON `data` field).
  - [x] `tasks ngrok` exposes API; `PUBLIC_WEBHOOK_BASE` in config.
- **Acceptance:** Met. 5 TDD cycles green: healthz; `RedisEventBus` round-trip vs live Redis; `POST /campaigns`; SSE stream; webhook 202.
- **Deps:** 0.2, 0.3
- **Status:** Done (TDD). Deviation: the `POST /campaigns` publish-stub was superseded in Slice 1.1 — it now starts `CampaignWorkflow` via the `WorkflowLauncher` seam, with event emission inside the workflow. SSE and `RedisEventBus` unchanged.

---

## Phase M1 — Tracer bullet (1 URL → 1 Short)

### Slice 1.1 — Temporal worker + trivial CampaignWorkflow
- **Goal:** Durable workflow runs end-to-end with one activity.
- **Tasks:**
  - [x] `workflows/worker.py` composition root registers `CampaignWorkflow` + `CrewActivities` (`emit_event`, `ping`); `workflows/campaign.py` (sandbox-safe, activities invoked by name); `common/domain.py` dependency-light dataclasses (`CampaignInput`/`CampaignResult`/`EmitEvent`).
  - [x] `POST /campaigns` starts the workflow via `WorkflowLauncher` seam (`TemporalWorkflowLauncher`, workflow id = `campaign-{id}` — idempotency anchor for 4.1), returns `campaign_id`.
  - [x] Workflow emits `campaign.started`/`campaign.completed` (via `emit_event` activity → bus).
  - [x] Operational smoke: workflow executed on **live** Temporal, both events read back from **live** Redis (`SMOKE_OK`).
- **Acceptance:** Met. Time-skipping test + live operational smoke both green.
- **Deps:** 0.4
- **Status:** Done. Added `WorkflowLauncher` seam and `common/domain.py` (sandbox-clean dataclasses). Config refactor done here: `env_file` removed from `Settings` (dotenv loading moved to `common/bootstrap.py`, called by `workflows/worker.py` and new `api/main.py`); `redis_url`/`temporal_address`/`public_webhook_base` got local defaults so a secrets-only `.env` works; secrets stay required. `tasks.ps1 api` serves `veocrew.api.main:app`.

### Slice 1.2 — Indexer activity (ingest + index + transcript)
- **Goal:** Real VideoDB perception in the workflow.
- **Tasks:**
  - [x] `videodb_io/media.py`: `MediaClient` Protocol seam + `VideoDBMedia` (async via `anyio.to_thread`; `upload`→`index_spoken_words(force=True)`→`get_transcript`). `activities/indexer.py` `IndexerActivities.index_source(IndexInput)→IndexResult`; idempotent on already-indexed (swallow "already exists").
  - [x] Emits `indexer.started` + `indexer.indexed` (with `video_id`).
  - [x] Wired into `CampaignWorkflow` (replaces `ping`; `CampaignResult.video_id`; `worker.py` registers `index_source` + `VideoDBMedia`).
  - [~] Long-op safety: `callback_url`/poll reconciliation — **deferred to Slice 2/4** (synchronous via seam now; activity timeout 15 min).
  - [~] Persist `Source` to state doc — **deferred to M2/M4** (no state store yet; events are the read model).
  - [ ] Cycle 5: gated live VideoDB smoke (short public video, `video_id` cached to `tests/.cache` so it never re-uploads — conserves 50-upload cap).
- **Acceptance:** Partial. 4 TDD cycles green (indexer ×3 + workflow-integration time-skipping). Cycle 5 live smoke pending.
- **Deps:** 1.1
- **Status:** In progress. Cycles 1–4 done. Added `MediaClient` seam (async wrapper over the sync SDK) and `CampaignResult.video_id`; `ping` retired. Deferrals as noted in Tasks. Cycle 5 live smoke is the only remaining 1.2 item.

### Slice 1.3 — Strategist (minimal) + Editor (one vertical Short)
- **Goal:** First real deliverable: one caption-burned vertical clip.
- **Tasks:**
  - [ ] `activities/strategist.py`: Gemini 2.5 Pro picks the single best ~30–60s moment from transcript → `{start,end,reason}` (structured output).
  - [ ] `activities/editor.py`: `video.search`/segment → `reframe(start,end,target="vertical")` → `add_subtitle()` → stream URL. Validate `start>=0`; handle "No results found".
  - [ ] Emit artifact event with the VideoDB player URL.
- **Acceptance:** Submit URL → workflow yields a vertical, caption-burned clip playable at `https://console.videodb.io/player?url=...`; appears in events. **This is the tracer bullet.**
- **Deps:** 1.2

---

## Phase M2 — Full repurpose crew (UC1) + UI

### Slice 2.0 — Sandbox Manager (tiered lifecycle)
- **Goal:** Temporal-owned shared sandbox pool so heavy models are available without per-campaign cold-start or credit burn (Decision #15, R-SANDBOX).
- **Tasks:**
  - [ ] `videodb_io/sandbox.py`: `ensure_sandbox(tier)` → `conn.create_sandbox` + `wait_for_ready`; cache active sandbox id; `stop()`.
  - [ ] Sandbox Manager as a long-lived Temporal workflow/activity: keep one shared **small** sandbox warm while campaigns are queued; **idle auto-stop** after configurable timeout; force-stop on pool drain.
  - [ ] Tier escalation hook: Strategist can request **medium** for heavy scene-indexing bursts; downgrade back to small when idle.
  - [ ] `Sandbox` state entity + `CostLedger` runtime accrual (per-runtime-hr); emit `sandbox.{started,warm,escalated,idle_stopped}` events.
  - [ ] Helper to thread `sandbox_id` into eligible VideoDB calls (no-op for non-eligible ops).
- **Acceptance:** First campaign starts a small sandbox; a 2nd queued campaign reuses it warm (no new create); after idle timeout it auto-stops; runtime cost appears in `CostLedger`; Temporal UI shows the manager workflow.
- **Deps:** 1.3

### Slice 2.1 — Scene indexing wired into Strategist (sandboxed)
- [ ] Indexer also `index_scenes` **with `sandbox_id`** (parse existing id from error); Strategist consumes spoken+scene context (Gemini context-cache the transcript/scene blob); Strategist may signal a medium-tier escalation for heavy bursts.
- **Acceptance:** Strategist plan cites visual + spoken evidence; cache hit logged on 2nd agent reusing context; scene index ran on the sandbox (sandbox event correlated to the campaign).
- **Deps:** 2.0, 1.3

### Slice 2.2 — Editor: clip set + highlight reel via Timeline
- [ ] Produce N clips per plan; build a 2–4 min highlight reel with `Timeline` (`add_inline` clips); optional generated background music track at low volume.
- **Acceptance:** Reel + ≥2 clips, all playable; reel respects plan ordering.
- **Deps:** 2.1

### Slice 2.3 — Copywriter agent
- [ ] Gemini 2.5 Flash + VideoDB `generate_text` produce LinkedIn post, X thread (≤5), YouTube title/desc/chapters, grounded in transcript + selected moments.
- **Acceptance:** Copy blocks in state doc; no claims absent from transcript (spot-check).
- **Deps:** 2.2

### Slice 2.4 — Distributor: draft package
- [ ] Assemble per-platform package (links, copy, thumbnail via `generate_thumbnail`/`generate_image`, suggested schedule); `GET /campaigns/{id}/package`.
- **Acceptance:** One JSON package with every UC1 artifact + valid VideoDB URLs.
- **Deps:** 2.3

### Slice 2.5 — React mission-control UI
- [ ] Submit bar; crew graph (8 nodes, live status); event feed (SSE/WebSocket); deliverables gallery with embedded VideoDB players; cost meter placeholder. Use `frontend-design` skill.
- **Acceptance:** Submitting a URL in the UI shows the crew animating live and final deliverables playable in-page.
- **Deps:** 2.4

---

## Phase M3 — GTM-intel path (UC2)

### Slice 3.1 — Scout: dedup + path routing
- [ ] `activities/scout.py`: content hash / VideoDB-id dedup; decide path (repurpose vs competitor); create campaign record.
- **Acceptance:** Re-submitting same source → deduped (no new upload), event says `deduped`.
- **Deps:** 2.4

### Slice 3.2 — Scout poller (competitor watch)
- [ ] Scheduled poller (local cron / Cloud Scheduler later) over a seeded competitor YouTube/RSS; new upload → start campaign on competitor path. `POST /competitors`.
- **Acceptance:** Seed a channel with a known recent video → poller auto-starts a campaign.
- **Deps:** 3.1

### Slice 3.3 — GTM-Intel Analyst
- [ ] Gemini 2.5 Pro: detect launch/pricing/positioning signals → battlecard (md) + counter-content brief; Editor cuts one counter clip.
- **Acceptance:** Competitor-path campaign produces battlecard + counter brief + 1 counter clip, rendered in UI.
- **Deps:** 3.2, 2.2

### Slice 3.4 — Localizer
- [ ] `dub_video`/`translate_transcript` → one dubbed reel variant (segment-limited, webhook+reconciliation).
- **Acceptance:** Dubbed variant playable; target language configurable.
- **Deps:** 2.2

### Slice 3.5 — RTSP "live mode" (optional toggle)
- [ ] `connect_rtstream` path + WebSocket events feeding Scout; demoed against a sample public stream. Best-effort, not on guaranteed slice.
- **Acceptance:** A live RTSP source triggers a campaign; clearly behind a feature flag.
- **Deps:** 3.2

---

## Phase M4 — Reliability hardening (R-* requirements)

### Slice 4.1 — Idempotency + content dedup (R-IDEM)
- [ ] Deterministic keys `(tenant, source_hash, plan_version)`; idempotent activities; partial-failure resume; no duplicate uploads.
- **Acceptance:** Kill worker mid-campaign → resumes & completes; re-run → zero new VideoDB uploads.
- **Deps:** 3.1

### Slice 4.2 — Rate-limit & quota governance (R-QUOTA)
- [ ] Token-bucket + concurrency limiter around all VideoDB/Gemini calls; Temporal backpressure; graceful degradation on plan-gated/quota errors (skip+annotate, not crash).
- **Acceptance:** Force a quota error → campaign degrades gracefully with an annotated artifact, not a hard failure.
- **Deps:** 4.1

### Slice 4.3 — Observability + cost metering (R-OBS)
- [ ] Structured per-campaign traces (agent, duration, retries); `CostLedger` for VideoDB (per-call) + Gemini (per-token) + sandbox (per-runtime-hr); live cost meter + remaining sandbox-credit gauge in UI; `/metrics`.
- **Acceptance:** UI shows per-campaign cost (incl. amortized sandbox runtime) + agent timings + remaining credits; trace exportable.
- **Deps:** 4.2

### Slice 4.4 — Multi-tenancy + isolation (R-MT)
- [ ] Tenant-scoped VideoDB collection, Redis namespace, Temporal workflow-id prefix, per-tenant quotas.
- **Acceptance:** Two tenants run concurrently with isolated artifacts/events/quotas.
- **Deps:** 4.3

---

## Phase M5 — GCP production deploy

### Slice 5.1 — Containerize
- [ ] Dockerfiles for worker + API; build/push to Artifact Registry.
- **Acceptance:** Images run identically to local compose.
- **Deps:** M4

### Slice 5.2 — Temporal Cloud + Cloud Run
- [ ] Connect to Temporal Cloud (mTLS); deploy worker (min-instances=1, warm) + API as Cloud Run services; webhook base = Cloud Run URL.
- **Acceptance:** A campaign runs fully on GCP; VideoDB webhook hits Cloud Run.
- **Deps:** 5.1 (fallback: self-hosted Temporal on a Compute Engine VM if Cloud signup gates).

### Slice 5.3 — GCS artifacts + Cloud Scheduler poller
- [ ] Store non-VideoDB artifacts/packages in GCS; Scout poller on Cloud Scheduler.
- **Acceptance:** Scheduled competitor poll runs in GCP and starts a campaign.
- **Deps:** 5.2

### Slice 5.4 — Secrets & hardening
- [ ] Secret Manager for keys; least-priv service accounts; structured logs to Cloud Logging.
- **Acceptance:** No secrets in env files in prod; logs queryable.
- **Deps:** 5.2

---

## Phase M6 — Demo polish & submission

### Slice 6.1 — Reproducible demo seeds
- [ ] Seeded source URL + seeded "competitor" video; one-command demo bootstrap; fixtures cache to conserve VideoDB uploads.
- **Acceptance:** Fresh machine → both paths run in < ~10 min.
- **Deps:** M3 (+ M5 if cloud demo)

### Slice 6.2 — Demo script + reliability beat
- [ ] Scripted run: UC1 → UC2 toggle → kill-worker-resume → dedup re-run.
- **Acceptance:** Dry-run passes 3× consecutively.
- **Deps:** 6.1, 4.1

### Slice 6.3 — Submission writeup + walkthrough
- [ ] ≤200-word description (what we built + how VideoDB is used: capture/RTStream + search/memory/context + actions); record video walkthrough; publish live link.
- **Acceptance:** Submission package complete per `BRIEF.txt` requirements.
- **Deps:** 6.2

---

## Guaranteed core (Tier-0, must ship even if everything else slips)
Slices **0.1–0.4 → 1.1–1.3 → 2.0–2.5 → 3.1**. That delivers UC1 end-to-end with a live UI, sandbox-backed heavy models, and dedup — a complete, demoable agentic VideoDB system. Everything from 3.2 onward is layered value.

## Cross-slice definition of done
- [ ] App still runs after the slice (compose up, submit a URL, get events).
- [ ] New behavior covered by at least one test (mock SDKs in unit tests; one live smoke test per phase).
- [ ] Events emitted for any new agent action (UI stays truthful).
- [ ] No secret committed; `VIDEO_DB_API_KEY` set by the user only.
- [ ] VideoDB upload count consciously conserved (dedup / fixtures).
- [ ] Sandbox never left running unmetered: any slice that uses it goes through the Sandbox Manager (warm-reuse + idle auto-stop), and runtime is accrued to `CostLedger`.
