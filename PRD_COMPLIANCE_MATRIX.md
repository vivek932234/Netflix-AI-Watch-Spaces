# PRD Compliance Matrix

Status definitions: **COMPLETED AND VERIFIED** means implementation and the stated evidence exist; **IMPLEMENTED BUT NOT VERIFIED** means code exists but acceptance evidence is missing; **PARTIALLY IMPLEMENTED** means only part of the requirement is present; **NOT IMPLEMENTED** means no meaningful implementation was found; **BLOCKED** means available evidence depends on unavailable external credentials/services or an unavailable test environment.

Evidence comes from repository inspection, automated tests, recorded local browser smoke tests, PostgreSQL migration/schema checks, and the local benchmark summarized in [TEST_REPORT.md](./TEST_REPORT.md). “Verified” is limited to the specific behavior tested; it does not imply production readiness.

## Epic 1 — Synchronized playback and social room

| PRD reference / requirement | Status | Evidence and gap |
|---|---|---|
| 6.1 room create, invite code, join, capacity | COMPLETED AND VERIFIED | `watch_spaces.py`; API tests cover creation, invalid code, join, leave, and capacity; prior browser smoke created a selected-title room |
| 6.1 authoritative host playback state and broadcast | IMPLEMENTED BUT NOT VERIFIED | Host-only `play`/`pause`/`seek` checks and state manager tests exist; independent playable clients were not used for measured end-to-end behavior |
| 6.1 client drift correction and new join sync | IMPLEMENTED BUT NOT VERIFIED | Server position projection/correction and HTML5 player corrections exist; no two-client measured drift run |
| 6.1 chat delivery, order, persistence, recent history | COMPLETED AND VERIFIED | WebSocket/API tests exercise chat persistence; prior browser smoke confirmed a message survives reload |
| 6.1 typing indicators, emoji reactions, online presence | IMPLEMENTED BUT NOT VERIFIED | WebSocket handlers and browser presence smoke exist; automated contract coverage is not comprehensive |
| 6.1 reconnect/resync without duplicate persisted leave | COMPLETED AND VERIFIED | Disconnect no longer writes a leave; prior browser reconnect and API tests verify membership behavior |
| 6.1 host moderation: mute, remove, lock, transfer | PARTIALLY IMPLEMENTED | Host-gated WebSocket handlers exist; tests cover host transfer but not all operations and races |
| 6.1 host disconnect deterministic pause/transfer | IMPLEMENTED BUT NOT VERIFIED | Handler pauses and transfers to a remaining participant or broadcasts disconnected; incomplete multi-client failure testing |
| 6.1 acceptance: mid-playback sync within 250 ms/2 sec; host action within 1 sec | IMPLEMENTED BUT NOT VERIFIED | Logic exists, but no real-client latency/drift measurement |
| NFR design for 50 participants and <500 ms fan-out | NOT IMPLEMENTED | No load test; connection manager is in-process and not horizontally distributed |

## Epic 2 — AI content engine

| PRD reference / requirement | Status | Evidence and gap |
|---|---|---|
| 6.2 authored timeline JSON/YAML ingestion and validation | COMPLETED AND VERIFIED | Admin-only upload route/UI and schema validation; tests cover authorization and upload path |
| 6.2 timeline retrieval of scene/character/glossary/trivia context | PARTIALLY IMPLEMENTED | Structured SQL timeline retrieval is present; Q&A now retrieves all event types up to the current timestamp, but retrieval relevance and full metadata coverage are not comprehensively tested |
| 6.2 grounded Q&A with source event references | IMPLEMENTED BUT NOT VERIFIED | Gemini service filters source IDs to retrieved IDs; deterministic unit tests cover filtering/fallback; live accuracy and hallucination resistance are not measured |
| 6.2 timeline-triggered trivia delivery within 1 sec for 95% markers | PARTIALLY IMPLEMENTED | Trivia data endpoint and host enable/disable exist; automatic marker delivery and timing evidence are missing |
| 6.2 versioned subtitle tracks and localization | PARTIALLY IMPLEMENTED | SRT/VTT parsing, host authorization, versioning, and activation code/tests exist; no complete browser playback-switch demo |
| 6.2 timed variation voting and common result application | IMPLEMENTED BUT NOT VERIFIED | Open/vote/close, duplicate-vote prevention and tie handling have tests; synchronized client application under simultaneous clients is unverified |
| LLM/RAG architecture | PARTIALLY IMPLEMENTED | Gemini-backed structured metadata retrieval exists; no embeddings/vector database/vector search, and no live P95/accuracy proof |

## Epic 3 — Dashboard and recommendation analytics

| PRD reference / requirement | Status | Evidence and gap |
|---|---|---|
| 6.3 dashboard history, active/upcoming rooms, quick rejoin | PARTIALLY IMPLEMENTED | Dashboard and `/watch-spaces/my-rooms` use persisted room data; exact scheduled-room and quick-rejoin acceptance paths need further browser coverage |
| 6.3 personalized hybrid recommendation rail | IMPLEMENTED BUT NOT VERIFIED | Interaction/genre/co-watch signals, cold-start ranking, watched-title exclusion, and details actions are implemented and covered by tests/browser smoke; no held-out Precision@5 |
| 6.3 session duration, peak participants, AI questions, trivia, chat metrics | PARTIALLY IMPLEMENTED | Duration, participant peak, AI-question and chat data are persisted/aggregated; trivia counts do not reconcile to a delivery event log |
| 6.3 admin timeline upload UI | COMPLETED AND VERIFIED | Admin-only form and backend authorization/validation tests |
| 6.3 malformed upload clear error | COMPLETED AND VERIFIED | Upload validation rejects malformed inputs with a client-facing validation error; tested at API level |

## Security, reliability, and deliverables

| PRD reference / requirement | Status | Evidence and gap |
|---|---|---|
| 10.1 JWT short-lived access and refresh flow | COMPLETED AND VERIFIED | Auth tests cover login, profile, rotation, reuse rejection, logout, and invalid credentials |
| 10.1 server-side viewer/host/admin RBAC, including WebSocket | COMPLETED AND VERIFIED | Viewer/admin and host control tests; prior browser check confirmed viewer movie browse/details/room creation |
| 10.1 input validation, injection and stored-XSS protection | PARTIALLY IMPLEMENTED | Pydantic and handler validation cover key fields and React escapes rendered text; prompt-injection resistance and a full sanitizer/security test are not established |
| 10.1 environment-only secrets | COMPLETED AND VERIFIED | `.env` is ignored; Compose uses required password configuration; no secret values are included in this report |
| 10.1 safe WebSocket credential transport | PARTIALLY IMPLEMENTED | The query-token handshake validates JWT and membership, but query strings can be captured by access logs; deployments must avoid logging query values or adopt a safer handshake |
| 10.2 non-AI REST P95 <200 ms | PARTIALLY IMPLEMENTED | One local `/health/database` benchmark: 28.24 ms P95; not an API-wide/concurrent measurement |
| 10.2 AI P95 <3 sec | BLOCKED | No live Gemini latency run available |
| 10.2 sync drift and fan-out thresholds | IMPLEMENTED BUT NOT VERIFIED | Correction logic exists; no independent-client measurements |
| 10.3 structured WebSocket/AI logs and correlation | PARTIALLY IMPLEMENTED | Room/user/connection and AI request identifiers/latency are logged; a single end-to-end session correlation ID and full coverage are not established |
| 10.3 graceful reconnect and health checks | COMPLETED AND VERIFIED | Reconnect behavior has browser/API evidence; API and DB health routes exist; no separate distributed gateway health endpoint |
| 12 deliverables: architecture, API, database docs, seed, tests, retrospective | COMPLETED AND VERIFIED | This audit adds/updates the requested documentation and seed/test references; evidence is linked from README |
| 12 evidence: two-browser playback, AI demo, subtitle switch, variation vote | PARTIALLY IMPLEMENTED | Prior browser smoke covers login/recommendations/room/chat/analytics, not the full required demo set |
| 13 complete Definition of Done | PARTIALLY IMPLEMENTED | Core flows work and tests pass, but performance targets, multi-client media, trivia, and full variation/subtitle evidence remain open |

## Prioritized implementation roadmap

| ID | PRD ref | Task | Existing files | Missing work / approach | Test approach |
|---|---|---|---|---|---|
| P0-1 | 10.1 | Add request throttling and upload limits | `backend/app/routers/auth.py`, `ai_qa.py`, `timeline.py`, `websocket.py` | Apply per-user/IP limits, content-size ceilings, and safe error handling; document operating defaults | Tests for limit boundaries, oversized files/messages, and retry behavior |
| P0-2 | 10.2, 13 | Measure multi-client synchronization | `backend/app/routers/websocket.py`, `frontend/src/components/VideoPlayer.jsx`, `backend/tests/` | Add two independently controlled browser clients with playable local test media and drift sampling | Report drift distribution and action propagation under repeatable conditions |
| P0-3 | 6.2 | Implement idempotent trivia marker delivery | `backend/app/routers/websocket.py`, `backend/app/models/session_analytics.py`, `frontend/src/pages/WatchRoomDetails.jsx` | Trigger each authored marker once as playback crosses it; persist deliveries and reconcile analytics | Two-client marker tests, duplicate/reconnect tests, latency measurement |
| P0-4 | 6.2, 12 | Verify Gemini grounded answer quality and latency | `backend/app/services/ai_qa_service.py`, `backend/app/routers/ai_qa.py` | Create controlled authored questions/known facts and a credentialed staging run | Source correctness, unknown-question, failure behavior, P95 report |
| P1-1 | 6.3 | Evaluate recommendation relevance | `backend/app/services/recommendation_service.py`, `backend/tests/` | Generate a held-out interaction dataset with relevance labels and tune only against it | Reproducible Precision@5 computation and baseline comparison |
| P1-2 | 6.2, 13 | Complete subtitle and variation browser journeys | `frontend/src/components/VideoPlayer.jsx`, `frontend/src/pages/WatchRoomDetails.jsx`, `backend/app/routers/variations.py`, `backend/app/routers/timeline.py` | Exercise language/version switch and simultaneous vote result in multiple clients | Browser tests for host authorization, switch without drift, vote deadline/tie/result |
| P1-3 | 10.2 | Benchmark REST and WebSocket under load | `backend/scripts/measure_api_latency.py`, `backend/app/services/websocket_manager.py` | Add representative authenticated endpoints, concurrent clients, and fan-out metrics | P50/P95/P99, error rate and room-join success report |
| P1-4 | 10.3 | Add durable distributed real-time coordination | `backend/app/services/websocket_manager.py`, deployment config | Introduce shared pub/sub/room state before using multiple workers | Multi-worker room/event tests and reconnect/failover tests |
| P2-1 | 6.3 | Reconcile analytics event counts | `backend/app/models/session_analytics.py`, `backend/app/routers/watch_spaces.py` | Persist explicit trivia-delivery and relevant interaction events; derive snapshots from source records | Compare a manually counted session to the API summary |
| P2-2 | 12 | Expand frontend integration automation | `frontend/package.json`, `frontend/src/` | Add component/browser test runner and deterministic API fixtures for tests only | Login, errors, empty states, create/join/leave, and admin denial flows |

## Definition of Done checklist

- [x] Registration/login, JWT profile access, refresh rotation, logout and protected routes have automated/browser evidence.
- [x] Authenticated room create/join/leave, host assignment, chat persistence, recommendation display and viewer RBAC have evidence.
- [x] Automated playback state, AI retrieval/source filtering and RBAC tests exist.
- [x] Architecture, API, database, setup, test, performance and retrospective documents are present.
- [ ] Two independent playable browser clients meet the drift and action-propagation targets.
- [ ] Live Gemini Q&A is measured under a controlled dataset and meets grounding/latency targets.
- [ ] Trivia marker delivery meets latency/accuracy criteria and reconciles with analytics.
- [ ] Subtitle/localization switch and narrative vote are demonstrated end-to-end across participants.
- [ ] Recommendation Precision@5 is measured on a held-out dataset.
- [ ] API and WebSocket load tests support the performance/capacity claims.
- [ ] A full browser/component integration suite covers the implemented UI journeys.
