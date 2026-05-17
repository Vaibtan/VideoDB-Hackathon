# PRD — VeoCrew

> **VeoCrew**: an autonomous, distributed multi-agent crew that turns one long-form devtool video — or a freshly detected competitor upload — into a complete, per-platform GTM campaign, watched live as the crew works.
>
> Built on **VideoDB** (perception + media memory + media actions) for the VideoDB Hackathon. Companion docs: `design-decisions.md` (why), `IMPLEMENTATION-PLAN.md` (how/when), `BRIEF.txt` (hackathon brief).

---

## 1. Problem & opportunity

Founder-led B2B SaaS devtool teams sit on high-signal long-form video (conference talks, demos, webinars, launch streams) but have **no video team** to repurpose it. The result: a 40-minute talk produces zero distribution. Separately, when a competitor ships, there is no fast loop from "they launched" to "we have a counter-narrative and clips out."

VideoDB makes machine perception, media memory, and media actions a backend primitive. The opportunity: an agent crew that *sees and hears* the source, *remembers* the salient moments, and *acts* — producing a multi-surface GTM campaign autonomously, for two triggers (own content; competitor signal) through one engine.

## 2. Goals & non-goals

**Goals**
- G1. From a single video URL, autonomously produce a per-platform GTM campaign (Shorts, highlight reel, LinkedIn/X copy + clips, one dubbed variant) with playable evidence links.
- G2. From a detected competitor upload, autonomously produce a battlecard + counter-content brief + counter clip, reusing the same crew.
- G3. Make the crew's work observable in real time (mission-control UI).
- G4. Engineer genuine reliability/scale: idempotency+dedup, rate/quota governance, observability+cost metering, multi-tenancy.
- G5. Ship a bulletproof, reproducible demo of both paths + a ≤200-word writeup.

**Non-goals**
- N1. Live social posting / OAuth (Distributor produces draft+preview only).
- N2. Desktop CaptureSession (macOS-only; excluded on Windows).
- N3. Human-in-the-loop editorial approval UI (auto-run; review is read-only).
- N4. Fine-tuning or custom models (Gemini + VideoDB managed models only).

## 3. Personas

- **Fey, devtool founder** (primary user/ICP): ships a launch talk, wants distribution by tomorrow, no editor on payroll.
- **Sam, solo growth hire**: monitors 3 competitors, needs counter-content within hours of a rival launch.
- **Hackathon judge** (evaluator): wants a clear agentic use case, meaningful VideoDB usage, a simple useful experience, a strong demo, creative perception/memory.

## 4. Use cases

- **UC1 — Repurpose-on-demand:** user submits a YouTube/file URL → full campaign package.
- **UC2 — Competitor watch:** Scout poller (or RTSP live mode) detects a new competitor video → battlecard + counter-content via the same crew.
- **UC3 — Live crew observability:** any campaign streams agent events, state transitions, artifacts, and a running cost meter to the UI.
- **UC4 — Safe re-run:** re-submitting the same source is deduped; partial failures resume without duplicate VideoDB spend.

## 5. System overview

```
                 ┌───────────────────────── Triggers ─────────────────────────┐
        UC1 URL submit (API)            UC2 Scout poller / optional RTSP live mode
                 └──────────────┬─────────────────────────┬────────────────────┘
                                ▼                          ▼
                     ┌─────────────────────────────────────────────┐
                     │  Temporal: CampaignWorkflow (durable, 1/run) │
                     │  orchestrates agent activities/child-wf      │
                     └───────────────┬─────────────────────────────┘
   Agents (Python workers):          │ emit/consume
   Scout · Indexer · Strategist ·    ├──────────────►  Redis Streams (event bus + state doc)
   Editor · Copywriter ·             │                         │
   GTM-Intel Analyst ·               │                         ▼
   Localizer · Distributor           │                FastAPI (SSE/WebSocket) ──► React mission-control UI
                                      ▼
                     VideoDB SDK (ingest · index · search · Timeline ·
                     reframe · dub · generate_*; sandbox_id on heavy ops;
                     callback_url ──► webhook ──► Temporal signal)
                                      │
   Sandbox Manager (Temporal-owned): tiered small/medium pool, wait_for_ready,
   keep-warm, idle auto-stop ──► supplies sandbox_id to Indexer/Editor/Copywriter/Localizer/Distributor
                                      │
                     Gemini API (tiered: 2.5 Pro reasoning / 2.5 Flash routing, context cache)
```

- **Execution truth:** Temporal workflow state. **Read model / live feed:** Redis Streams + state doc. State mutations go through the workflow; the UI consumes append-only events.
- **Async media:** VideoDB `callback_url` → FastAPI webhook → Temporal signal; Temporal timer triggers a reconciliation poll if no callback by deadline.
- **Sandbox:** a Temporal-owned Sandbox Manager runs a tiered small/medium compute pool (hourly-billed). It creates/`wait_for_ready`/keeps-warm a shared small sandbox across queued campaigns, escalates to medium on Strategist request for heavy scene-indexing bursts, and idle-auto-stops to protect the fixed credit pool. Every sandbox-eligible call threads `sandbox_id`.

## 6. The crew — functional requirements

Each agent is a Temporal activity/child-workflow, emits structured events to Redis Streams, is idempotent on a deterministic key, and is tenant-scoped.

| # | Agent | Inputs | Responsibilities | VideoDB / LLM | Key outputs |
|---|-------|--------|------------------|---------------|-------------|
| A1 | **Scout** | URL submit; poller tick; RTSP url | Detect new source; **content dedup**; create campaign; choose path (repurpose vs competitor) | Gemini 2.5 Flash; `youtube_search`/RSS; `connect_rtstream` (opt) | `campaign` record, `source_ref` |
| A2 | **Indexer** | source_ref | `upload` → `index_spoken_words` + `index_scenes`; fetch transcript | VideoDB | `video_id`, transcript, scene index id |
| A3 | **Strategist** | transcript, scene index | Campaign plan: moment shortlist, per-platform angle, #clips, target languages | Gemini 2.5 Pro (context-cached) | `campaign_plan` (structured) |
| A4 | **Editor** | plan, video_id | Semantic-search moments; cut clips; `reframe` vertical; burn captions; build highlight reel via Timeline | VideoDB; Gemini 2.5 Flash (selection) | clip stream URLs, reel URL |
| A5 | **Copywriter** | plan, transcript, selected moments | Grounded LinkedIn post, X thread, YouTube title/desc/chapters | Gemini 2.5 Flash + VideoDB `generate_text` | copy blocks |
| A6 | **GTM-Intel Analyst** (UC2) | competitor video, transcript, scenes | Detect launch/pricing/positioning; battlecard + counter-content brief | Gemini 2.5 Pro | `battlecard`, `counter_brief` |
| A7 | **Localizer** | reel/clips, plan | Produce 1 dubbed variant | VideoDB `dub_video`/`translate_transcript` | dubbed stream URL |
| A8 | **Distributor** | all artifacts | Validate + assemble per-platform draft package + suggested schedule | Gemini 2.5 Flash | `delivery_package` |

> **Sandbox-eligible agents:** Indexer (scene/visual index), Editor (FLUX thumbnails/visual ops), Copywriter & Localizer (OmniVoice TTS/voice), Distributor (image gen) must thread `sandbox_id` from the Sandbox Manager. Spoken-word indexing, search, Timeline composition, transcode, and reframe do **not** require the sandbox.

**Per-platform output contract**
- LinkedIn: post copy + native vertical clip (≤90s) + thumbnail.
- YouTube Short: vertical caption-burned clip (≤60s) + title/description.
- X: thread (≤5 posts) + clip.
- Blog: highlight reel (2–4 min) embeddable VideoDB player link + chapter list.
- One dubbed variant of the reel (default target language configurable).
- Competitor path (UC2): battlecard (md), counter-content brief, one counter clip.

## 7. Cross-cutting requirements

- **R-IDEM** Idempotency + content dedup: deterministic `campaign_id`/asset keys from (tenant, source hash/VideoDB id, plan version). Re-runs no-op or resume; no duplicate VideoDB uploads.
- **R-QUOTA** Rate-limit & quota governance: token-bucket + concurrency limiter wrapping every VideoDB and Gemini call; Temporal backpressure; graceful degradation when plan-gated/quota-exhausted (skip+annotate, not crash).
- **R-SANDBOX** Sandbox lifecycle governance: a Temporal-owned Sandbox Manager creates/keeps-warm a shared small-tier sandbox across queued campaigns, escalates to medium on Strategist request, idle-auto-stops after a configurable timeout, and force-stops on workflow-pool drain. No campaign blocks indefinitely on `wait_for_ready`; sandbox runtime is metered as a time cost (see R-OBS). Decision #15.
- **R-OBS** Observability + cost metering: structured per-campaign trace (agent, duration, retries), VideoDB (per-call) + Gemini (per-token) + **sandbox (per-runtime-hour)** cost meter surfaced live in UI.
- **R-MT** Multi-tenancy + isolation: tenant-scoped VideoDB collections, Redis namespaces, Temporal workflow IDs, per-tenant quotas.
- **R-REL** Reliability: Temporal durable retries/timers; webhook+reconciliation for async media; partial-failure resume; no single agent failure aborts recoverable campaigns.

## 8. API surface (FastAPI)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/campaigns` | UC1: submit source URL (+ tenant, options) → `campaign_id` |
| GET | `/campaigns/{id}` | Campaign state doc (read model) |
| GET | `/campaigns/{id}/events` | SSE/WebSocket live event stream (from Redis Streams) |
| GET | `/campaigns/{id}/package` | Final delivery package (links, copy, schedule) |
| POST | `/competitors` | Register competitor channel/RSS/RTSP for Scout |
| POST | `/webhooks/videodb` | VideoDB `callback_url` sink → Temporal signal |
| GET | `/healthz` `/metrics` | Liveness + Prometheus-style metrics/cost |

## 9. Data model (logical)

- **Tenant**(id, name, quotas, videodb_collection_id)
- **Campaign**(id, tenant_id, path[repurpose|competitor], source_ref, source_hash, status, plan_version, cost_summary, created_at)
- **Source**(ref, type[youtube|file|rtsp], videodb_video_id, transcript_ref, scene_index_id)
- **CampaignPlan**(campaign_id, moments[], per_platform_angles, languages, version)
- **Artifact**(id, campaign_id, kind[clip|reel|copy|thumbnail|dub|battlecard], videodb_url, meta)
- **Event**(campaign_id, ts, agent, type, payload) — Redis Stream entries (append-only)
- **Sandbox**(id, tier[small|medium], status, started_at, stopped_at, hourly_rate, attached_campaign_ids[]) — shared/warm; lifecycle owned by Sandbox Manager
- **CostLedger**(campaign_id, provider[videodb|gemini|sandbox], op, unit_type[call|token|runtime_hr], units, est_cost)

## 10. UX — mission control (React)

- **Submit bar**: URL + tenant + options (target languages, platforms).
- **Crew graph**: 8 agent nodes; live status (idle/running/done/failed/skipped), edges show data flow; pulses on events.
- **Event feed**: chronological Redis-stream events with timestamps and links.
- **Deliverables gallery**: embedded VideoDB players (`https://console.videodb.io/player?url=...`), copy blocks with copy-to-clipboard, battlecard render, downloads.
- **Cost meter**: running per-campaign estimate — VideoDB (per-call) + Gemini (per-token) + amortized sandbox runtime — plus remaining sandbox-credit gauge.
- **Mode toggle**: UC1 (paste URL) ↔ UC2 (competitor watch — pick seeded channel / show RTSP live mode).

Built with the `frontend-design` skill for a distinctive, non-generic, production-grade look.

## 11. Success metrics

- **Demo:** both paths run end-to-end on a clean machine in < ~10 min wall-clock; every artifact opens via a VideoDB link.
- **Reliability:** kill a worker mid-campaign → campaign resumes and completes (Temporal). Re-submit same URL → deduped, zero new VideoDB uploads.
- **Quality bar:** Shorts are vertical + caption-burned + on-topic to the Strategist's selected moments; copy is grounded (no hallucinated claims vs transcript).
- **Cost:** per-campaign Gemini+VideoDB spend visible and within seeded credit budget.
- **Submission:** working demo (video walkthrough + live link) + ≤200-word description of what was built and how VideoDB is used.

## 12. Demo script (both paths, toggled)

1. **UC1**: Paste a devtool conference talk URL → crew graph lights up Scout→Indexer→Strategist→Editor→Copywriter→Localizer→Distributor → open the Shorts/reel in the VideoDB player, show LinkedIn/X copy, show cost meter.
2. **UC2**: Flip to competitor mode, "a competitor just shipped" (seeded video) → Scout detects → same crew → GTM-Intel Analyst battlecard + counter clip.
3. **Reliability beat**: kill a worker mid-run, show Temporal resume; re-submit URL, show dedup.

## 13. Risks & mitigations

> Single authoritative risk register for the project. "From decision" links each risk to the originating decision in `design-decisions.md` (which points here rather than restating).

| Risk | Mitigation | From decision |
|------|------------|---------------|
| VideoDB plan-gating (scene search / `generate_image` / voice) | Sandbox (#15) unlocks the heavy models (vision/FLUX/OmniVoice); R-QUOTA graceful degradation as backstop | #15, #14 |
| Sandbox left running → silent credit burn ($1/hr–$3.50/hr against fixed $1,000) | Sandbox Manager idle auto-stop + Temporal-driven stop on workflow drain; runtime surfaced in cost meter | #15 |
| VideoDB 50-upload free cap during dev | Dedup + local fixtures cache of `video_id`s | #14 |
| Reframe/dub timeouts on long videos | Always segment via `start`/`end`; webhook+reconciliation; trim on Timeline first | #10 |
| Temporal Cloud signup gate (prod) | Self-hosted Temporal-on-VM fallback | #5 |
| Gemini tiering fiddly | Pre-approved single-model (2.5 Flash) fallback | #9 |
| Lost VideoDB webhook | Temporal-timer reconciliation poll | #10 |
| Scope (8 agents, 2 paths, UI) | Phased plan with guaranteed Tier-0 core (see `IMPLEMENTATION-PLAN.md`) | #7, #13 |
| VideoDB desktop CaptureSession is macOS-only (Windows dev machine) | Excluded; not on any critical path (RTSP + URL ingest only) | #1 |

## 14. Milestones (see IMPLEMENTATION-PLAN.md for slices)

- **M0** Scaffolding & infra skeleton (docker-compose: Temporal, Redis, FastAPI, worker; ngrok webhook).
- **M1** Tracer bullet: 1 URL → 1 vertical Short, end-to-end through Temporal + 1 live event.
- **M2** Full repurpose crew (UC1) + mission-control UI.
- **M3** GTM-intel path (UC2) + Analyst/Localizer/Distributor.
- **M4** Reliability hardening (idempotency/dedup, quota, observability/cost, multi-tenancy).
- **M5** GCP deploy (Cloud Run + Temporal Cloud + GCS + Cloud Scheduler).
- **M6** Demo polish + submission writeup.
