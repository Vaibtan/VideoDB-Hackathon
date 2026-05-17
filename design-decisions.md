# VeoCrew — Design Decisions

> Record of every decision resolved in the `grill-me` session (2026-05-17), with reasoning, implications, and rejected alternatives. This is the authoritative "why" document; `PRD.md` is the "what" and `IMPLEMENTATION-PLAN.md` is the "how/when".

Legend: **D** = Decision · **R** = Reasoning · **I** = Implications · **X** = Rejected alternatives.

---

## 1. Core use case

- **D:** Hybrid — an autonomous content-**repurposing** pipeline *and* a **GTM competitive-intel** monitor, sharing one agent crew.
- **R:** The hackathon rewards a clear agentic use case + creative use of perception/memory. A hybrid demonstrates the crew is general (one engine, two entry points) rather than a one-trick pipeline, and matches the "content creation, marketing, GTM" mandate end-to-end. The user explicitly wants a distributed system; a hybrid with multiple triggers justifies that complexity.
- **I:** Two entry points (on-demand URL; competitor-monitor) feeding one shared crew. Higher scope — justified by the 2+ week timeline.
- **X:** *Pure repurposing agent* (strong demo but narrow GTM story); *pure GTM-intel agent* (B2B-relevant but demo depends on real competitor signal); *live webinar copilot* (fragile live dependency).

## 2. GTM-intel input mechanism

- **D:** Both — a scheduled YouTube/RSS poller as the dependable spine, plus an optional true RTSP/RTMP "live mode" toggle.
- **R:** VideoDB's `connect_rtstream()` ingests RTSP/RTMP **live** streams only — it cannot "watch a YouTube channel." A poller is the only reproducible way to detect competitor uploads and is demo-safe (seed a known channel). RTSP is kept as an optional showcase of real-time perception when a reliable live source exists.
- **I:** Need a Cloud Scheduler / cron-driven Scout poller + dedup. RTSP path is best-effort, not on the guaranteed demo slice.
- **X:** *RTSP-only* (impressive but fragile on demo day); *manual URL submission only* (kills the autonomous/distributed story).

## 3. Autonomy model

- **D:** Multi-agent crew coordinating via a shared blackboard.
- **R:** Strongest "agentic" narrative for judges and the best fit for a genuinely distributed system, which is the user's stated goal. Specialized agents map cleanly onto the repurposing + GTM stages.
- **I:** Highest coordination complexity and failure surface — mitigated by Temporal durability and the 2+ week budget.
- **X:** *Planner-driven single agent* / *deterministic pipeline* (read as "workflow", weaker distributed story); *hybrid planned-DAG* (good balance but less ambitious than the user wanted).

## 4. Orchestration framework

- **D:** Temporal + Python workers.
- **R:** VideoDB's SDK is Python-only, forcing a Python agent runtime. Temporal gives durable execution, automatic retries, replayable state, timers, and signals — directly serving the reliability/1M-DAU framing. Agents become workflows/activities with bulletproof recovery.
- **I:** Requires a Temporal server (self-hosted locally via docker-compose; Temporal Cloud in production). Long-running workers ⇒ Cloudflare Workers ruled out for the worker tier.
- **X:** *LangGraph* (good, less durable than Temporal); *Claude Agent SDK custom orchestrator* (we are on Gemini, not Claude — see #9); *CrewAI* (opinionated, weaker scaling internals).

## 5. Deployment target

- **D:** Local-first (docker-compose + ngrok) until everything works, then GCP Cloud Run + Temporal Cloud.
- **R:** Local-first de-risks integration and iterates fast with zero cloud cost. GCP is the natural production target: Cloud Run runs warm Python Temporal workers, Temporal Cloud removes ops burden, and it aligns with the Gemini/Vertex ecosystem (user's Google credits).
- **I:** Two environments to support; webhook URL differs (ngrok locally, Cloud Run URL in prod) — config-driven. Temporal Cloud signup gate is a known risk for the prod phase.
- **X:** *GKE + self-hosted Temporal* (best scaling story, too heavy now); *all-local only* (no real scalable-deployment claim); *Cloudflare Workers* (cannot host stateful Python workers).

## 6. ICP & output surface

- **D:** ICP = B2B SaaS devtool with founder-led GTM and no video team. Outputs = LinkedIn post + native vertical clip, YouTube Short, X thread + clip, blog-embed highlight reel, 1 dubbed variant.
- **R:** This persona resonates directly with hackathon judges (they are this persona), makes the value obvious, and produces a visually rich, multi-surface demo. A no-video-team ICP makes the autonomy genuinely valuable rather than a gimmick.
- **I:** Copywriter/Localizer/Distributor behaviors are specced to these exact surfaces; demo narrative is founder-led.
- **X:** *Demand-gen team* (broader, less punchy); *creator/media brand* (great visuals, weak GTM tie-in); *DevRel/PMM* (good GTM-intel fit, more setup to demo).

## 7. Crew roster

- **D:** Full roster, all in scope: Scout, Indexer, Strategist, Editor, Copywriter, GTM-Intel Analyst, Distributor, Localizer.
- **R:** The 2+ week timeline supports it; the full crew tells the complete content→GTM story and maximizes the "creative use of perception and memory" judging criterion.
- **I:** Eight agents to build, test, and orchestrate. Phasing in the implementation plan protects a guaranteed core (Scout→Indexer→Strategist→Editor→Copywriter) with Analyst/Localizer/Distributor layered after.
- **X:** *Core-only roster* (safer, but the user explicitly opted into the full set).

## 8. Coordination substrate (blackboard)

- **D:** Redis Streams event bus + a campaign state document; Temporal drives execution, Redis is coordination + the live UI feed.
- **R:** Gives a real-time "watch the crew work" experience that directly boosts the "strong demo / simple useful experience" criteria, while Temporal remains the durable source of execution truth. Redis Streams provide ordered, replayable, consumer-group-friendly events.
- **I:** One extra moving part (Redis) beyond Temporal; need a clear ownership rule — Temporal workflow state is authoritative for *execution*, the Redis/Postgres state doc is the authoritative *read model* for UI/API. Watch for state-mutation races; mutations go through the workflow, projections are append-only events.
- **X:** *Temporal state + Postgres projection* (clean, but less live-feel); *Postgres-as-blackboard* (race-prone); *pure Temporal* (awkward to query/list for a dashboard).

## 9. LLM / reasoning layer

- **D:** Gemini API only (user has Google AI credits, **not** Claude). Tiered: Gemini 2.5 Pro for Strategist & GTM-Intel Analyst; Gemini 2.5 Flash for Scout/Editor/Copywriter routing. Context caching for the shared transcript/scene context. VideoDB `generate_text` used for grounded media summaries where the transcript already lives server-side.
- **R:** Hard credit constraint dictates Gemini. Tiering controls cost/latency (Pro only where deep reasoning pays off). Context caching avoids re-sending large transcripts across the many agents that consume them. VideoDB `generate_text` is "free-ish" grounded reasoning where context is already on their servers. Aligns with the eventual GCP/Vertex deployment.
- **I:** Agent tool-calling and prompt-caching designed around Gemini's API semantics (function calling, `cachedContent`), not Anthropic's. A thin LLM-abstraction layer isolates provider specifics.
- **X:** *Claude API* (no credits); *VideoDB `generate_text` only* (weak agentic tool-loop control); *single-model Gemini everywhere* (simpler but less cost-optimal — kept as a fallback if tiering proves fiddly).

## 10. Async handling of VideoDB long ops

- **D:** Hybrid — pass `callback_url` to VideoDB → FastAPI webhook → Temporal signal, with a Temporal-timer reconciliation poll as fallback if no callback arrives by deadline.
- **R:** Event-driven webhooks are efficient and showcase real distributed design; the reconciliation poll guarantees forward progress if a webhook is lost — essential for the reliability narrative. Indexing/reframe/dub/transcode are slow and must not block workers.
- **I:** Need a public webhook endpoint (ngrok locally, Cloud Run URL in prod) and durable correlation between VideoDB jobs and waiting workflows (idempotent signal keys).
- **X:** *Polling-only* (simpler, self-contained, less efficient — fallback path reuses this); *callbacks-only* (fragile to lost webhooks); *synchronous blocking calls* (ties up workers, risks activity timeouts).

## 11. Distribution behavior

- **D:** Draft package + preview only — per-platform package (VideoDB stream/clip links, copy, thumbnail, suggested schedule) surfaced in UI with copy/download. No live posting, no OAuth.
- **R:** Honest, robust, and demo-safe; lets judges inspect every artifact without OAuth brittleness or rate limits on demo day. The agentic value is in *producing* the campaign, not the final POST.
- **I:** Distributor assembles and validates a structured package; "publish" is explicitly out of scope (documented as a stretch).
- **X:** *One real integration* / *webhook-outbound* / *full multi-platform posting* (all add OAuth/secrets and demo-day fragility for marginal narrative gain).

## 12. Frontend / demo surface

- **D:** FastAPI backend (SSE/WebSocket bridging Redis Streams) + a polished React "mission-control" UI: live agent activity feed, campaign state graph, deliverables gallery with embedded VideoDB players. Built with the `frontend-design` skill.
- **R:** The live "watch the crew work" view is the demo centerpiece and the differentiator on the "strong demo / useful experience" criteria. React enables the polished, real-time visualization judges remember.
- **I:** Largest single build chunk; needs the SSE/WebSocket bridge and a clean state-graph component. Phased so an API-only path works before the UI is polished.
- **X:** *HTMX/SSE lightweight dashboard* (70% wow / 30% effort fallback); *terminal TUI* (on-brand but less judge-friendly); *API-only* (weakest experience score).

## 13. Time & team

- **D:** Extended, 2+ weeks (solo).
- **R:** This is the constraint that bounds all other scope. 2+ weeks justifies the full crew, both demo paths, the React UI, and the GCP production deploy with reliability hardening.
- **I:** Implementation plan is phased across ~2 weeks with a guaranteed Tier-0 core shippable early and stretch layers after.

## 14. Reliability / scale properties (built, not just claimed)

- **D:** All four: (a) idempotency + content dedup; (b) rate-limit & quota governance around VideoDB and Gemini; (c) observability + per-campaign cost metering (judge-facing); (d) multi-tenancy + isolation.
- **R:** Backs the 1M-DAU framing with real engineering. (a) prevents duplicate VideoDB spend / double campaigns and enables safe re-runs; (b) protects the demo from quota death and adds backpressure/graceful degradation; (c) is a strong judge-facing "production-grade" signal and surfaces cost in the UI; (d) is required for the genuine multi-tenant SaaS story.
- **I:** Adds schema (tenant scoping, dedup keys), a rate/concurrency limiter layer, structured tracing, and a cost meter — all phased after the core works end-to-end.
- **X:** *Temporal-only* (retries/durability free but the rest is bespoke and explicitly wanted).

## 15. VideoDB sandbox usage & lifecycle

- **D:** Use the VideoDB hackathon **sandbox** (dedicated hourly-billed compute pool; $1,000 credits, $1/hr small / $3.50/hr medium). Strategy = **tiered**: a shared small-tier sandbox pool with Temporal-driven idle auto-stop, and the Strategist may request a medium-tier sandbox for heavy scene-indexing bursts. `sandbox_id` is passed into supported indexing/generation calls; sandbox is stopped to end billing.
- **R:** The sandbox unlocks the compute-heavy models VeoCrew depends on — vision models (scene indexing), FLUX (thumbnails), OmniVoice (TTS/voice clone) — and is exactly what dissolves the plan-gating risk. Billing is by *runtime, not per call*, so a shared warm pool amortizes cold-start across queued campaigns; idle auto-stop protects the fixed $1,000; medium-on-demand buys speed only when a workload justifies it.
- **I:** Adds a **Sandbox Manager** (lifecycle: create/`wait_for_ready`/keep-warm/idle-stop/tier-select) owned by the orchestration layer; every sandbox-eligible VideoDB call must thread `sandbox_id`; the cost meter must account for **hourly sandbox runtime** (a fixed/time cost) separately from per-call VideoDB/Gemini costs. Forgetting to stop the sandbox is a credit-burn risk (tracked in `PRD.md` §13).
- **X:** *Shared pool + idle auto-stop, small only* (simple, but no burst headroom); *per-campaign ephemeral* (clean isolation, wastes cold-start + partial-hour billing on short runs); *always-on manual* (easy silent credit burn, no prod story).

---

## Open risks

Risks arising from these decisions are tracked — with mitigations and back-links to the originating decision number — in the single authoritative risk register: **`PRD.md` §13 (Risks & mitigations)**. Not restated here to keep the docs orthogonal.
