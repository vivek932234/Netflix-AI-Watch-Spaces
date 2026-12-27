# Engineering Retrospective

## What is implemented

This project grew from the original React/FastAPI/PostgreSQL application into a connected Watch Space flow with JWT/refresh authentication, viewer/admin authorization, room creation/join/leave, host controls, persisted chat, WebSocket presence and playback state, structured timeline Q&A, subtitle version records, narrative voting, user interactions, hybrid heuristic recommendations, room analytics, and an admin timeline upload surface.

The audit also added a repeatable sample timeline seed, an additive room-start timestamp migration, a local REST timing script, model/schema alignment, and focused regression tests. Two security/data-integrity corrections in this audit ensure TMDB exceptions are not returned to API callers and client-provided co-watcher IDs cannot influence recommendation ranking without shared-room evidence.

## What was deliberately not claimed as complete

- Multi-client playback drift, WebSocket fan-out, 50-participant capacity, Gemini P95/grounding accuracy, and recommendation Precision@5 were not measured.
- The trivia endpoint/settings exist, but automatic marker delivery and exact trivia analytics reconciliation were not established end-to-end.
- The AI retrieval layer uses structured timeline rows; vector embeddings and vector search are not present and were not needed to implement the current authored metadata path.
- Docker configuration was validated, but containers were not built or run in the final check.
- Full browser E2E and component automation remain absent; prior local browser smoke testing covered core dashboard/recommendation/room journeys, not all controls.

## Lessons

- A production build is useful but cannot prove navigation, backend contracts, or browser authorization; browser evidence must name the exact journey exercised.
- Offline database tests need to distinguish SQLite coverage from PostgreSQL migration/schema verification.
- Trust boundaries include analytics inputs: a client-supplied co-watcher list was not authoritative and needed server-side derivation.
- Returning upstream exception text is not an acceptable substitute for useful client errors. Keep diagnostics in server logs and return a stable, safe error contract.
- Real-time performance is an end-to-end property; unit tests for drift correction are not a measured multi-client result.

## Recommended next work

1. Add a two-browser playable-media test harness and report measured drift/fan-out with controlled network conditions.
2. Implement and measure idempotent timeline-marker trivia delivery, then reconcile event counts with analytics.
3. Generate an explicit held-out recommendation dataset and measure Precision@5.
4. Add end-to-end coverage for subtitle switching and variation voting across two clients.
5. Add rate limits and request-size limits for auth, chat, AI, and uploads; review WebSocket token transport and query-string logging.
6. If deploying multiple workers, add distributed WebSocket fan-out/room state before increasing capacity claims.
7. Run authenticated REST/load tests and live Gemini/TMDB checks in a credentialed, non-production staging environment.
