# Netflix AI Watch Spaces — Test Report

## Watch Space Chat UI redesign

- `npm.cmd run lint` — **passed**.
- `npm.cmd run build` — **passed** (Vite production build).
- Targeted backend regression:
  `backend\venv\Scripts\python.exe -m pytest tests/test_watch_spaces_api.py::test_websocket_auth_playback_authorization_chat_and_host_transfer -q`
  — **1 passed**, 1 Starlette/httpx deprecation warning. The test exercises two
  WebSocket clients, chat broadcast/persistence, host playback authorization,
  playback broadcast/correction, and host transfer.
- Shared browser: sent a message from the redesigned UI using Enter and
  observed it on the second WebSocket client; sent a participant message and
  observed it render in the host UI; the thumbs-up action broadcast to the
  second client.
- Shared browser: confirmed empty Send is disabled, Shift+Enter inserts a
  newline, both persisted messages return after page reload, and the room
  WebSocket reconnects after navigating away and reopening the room.
- Responsive check at a 390px configured viewport: document width matched the
  client viewport after fixing long room-heading wrapping; the chat panel's
  own scroll width also matched its width.
- Limitation: browser offline emulation did not trigger a WebSocket close, so
  automatic retry on a real network drop was not verified. The existing
  reconnect-on-close code was not changed.
- Local QA accounts and a QA room were created and retained for the real-browser
  test; no user or project data was deleted.

## Latest audit verification

Validation run after the latest code changes:

- Backend: `backend\venv\Scripts\python.exe -m pytest -q` — **32 passed**, **0 failed**, 1 Starlette/httpx deprecation warning.
- Frontend: `npm.cmd run lint` — **passed**.
- Frontend: `npm.cmd run build` — **passed** (Vite production build).
- PostgreSQL: Alembic current and head both `20261227_04`; `alembic check` reported **No new upgrade operations detected**.
- OpenAPI route registration: checked; authentication, titles, TMDB, recommendations, Watch Spaces, analytics, timeline, subtitle, and variation routes are registered.
- Docker: configuration was validated in the previous audit checkpoint; containers were not built or started for this final run.

New regression coverage verifies:

- Client-supplied co-watcher IDs are ignored unless persisted Watch Space participation proves a shared room; recommendation ranking also ignores forged legacy JSON values.
- A confirmed room co-watcher contributes to recommendations.
- TMDB upstream exception details are not returned in HTTP error bodies.
- Character and glossary timeline entries up to the question timestamp reach AI context; future entries are excluded.

Code changes in this audit also include passing full structured timeline payloads to grounded Q&A, preventing co-watch preference poisoning, and normalizing TMDB upstream failures to a safe 502 response.

## Movies page authorization — prior browser verification

### Root cause

The Movies page loaded TMDB results, but its “Create Watch Space” action unconditionally called `POST /titles/import/{tmdb_id}`. That endpoint correctly requires the `admin` role, so viewers received HTTP 403 with “Insufficient permissions” before the room form could open. Role checks were also exact-case comparisons even though role values can differ in casing.

### Automated

- Backend: **21 passed**, 1 Starlette/httpx deprecation warning.
- Coverage includes authenticated viewer catalogue/detail access, viewer room creation from TMDB metadata, viewer denial of admin import/timeline actions, and uppercase `VIEWER`/`ADMIN` role handling.
- Frontend production build: **passed**.
- ESLint on `ProtectedRoute.jsx`, `Dashboard.jsx`, and `MovieDiscovery.jsx`: **passed**.

### Browser

- Registered and authenticated a QA viewer account; logged it out after verification.
- Movie catalogue loaded, including Avengers: Doomsday.
- Viewer opened the movie details dialog and successfully created a Watch Space for the selected title.
- The creation flow returned success and listed the room with the selected movie and host participant. No permission error appeared.
- QA account and room records were retained; no existing records were deleted.

## Recommendations and Social Watch — earlier verification

### Automated backend at that checkpoint

- Command: `backend\venv\Scripts\python.exe -m pytest tests -q` from `backend`
- Result: **19 passed** at that earlier checkpoint. The latest result is listed above and supersedes old counts below.
- New coverage verifies authenticated cold-start recommendations, watch-interaction recording, watched-title exclusion, genre-based ranking, authentication enforcement, and room-end analytics persistence.

### Frontend

- `npm.cmd run build` from `frontend`: **passed**.
- ESLint on changed dashboard/route components: **passed**.
- Full `npm.cmd run lint`: **failed on 17 errors and 2 warnings** in AuthContext, MovieDiscovery, WatchRoomDetails, and WatchRooms. No unrelated lint cleanup was made.

### Browser and live local PostgreSQL integration

- Dashboard rendered actual catalog-backed recommendations with poster, title, overview, genre, rating, and working details/watch actions.
- View Details loaded title data from the authenticated frontend.
- Created a Watch Space through the browser; it appeared in the user's room list with its selected title and host participant.
- WebSocket reached “Connected to Watch Space” and showed the host as online.
- Sent a chat message through the room UI and confirmed it remained visible after reloading the room.
- Started and ended a Watch Space successfully after fixing analytics persistence.
- The browser run created three QA Watch Spaces in PostgreSQL; two are ended and one remains scheduled after the initial reconnect reproduction. No records were deleted.
- The browser's YouTube iframe reported unsupported video codec/failed external requests. Playback and multi-client drift were not verified.
- A prior browser attempt exposed that WebSocket disconnects incorrectly marked persisted participants as having left; this was fixed. The resulting reconnect path was verified in a new room.

### Automated backend

- Command: `python -m pytest -q`
- Result at that earlier checkpoint: 16 passed; a later checkpoint reached 21. The latest result is listed at the top of this report.
- Test database: isolated in-memory SQLite
- Coverage areas:
  - Registration and login
  - Invalid credentials
  - Incorrect password for a registered user
  - Unregistered email
  - JWT profile access
  - Refresh rotation
  - Refresh reuse rejection
  - Logout and post-logout refresh rejection
  - Unauthorized API access
  - Watch Space creation, invalid join code, join, and leave
  - Admin timeline upload authorization
  - SRT and VTT parsing
  - Playback state manager
  - Cold-start recommendations
  - Grounded AI source validation
  - Missing-context AI fallback

### Frontend

- Command: `npm.cmd run build`
- Result: passed
- Vite output rendered successfully.

### Live backend

- `/` returned HTTP 200.
- `/health/database` returned HTTP 200 with database connected.
- `/openapi.json` returned HTTP 200.
- Migration head: `20261227_03`.

### Local REST performance

- Requests: 100
- Average: 35.32 ms
- P95: 65.82 ms
- Maximum: 220.7 ms

This is a local development benchmark, not a production or distributed load test.

### Browser

- `/login` rendered successfully in an integrated browser.
- Login page heading, email field, password field, submit button, and register link were visible.
- Browser registration created a temporary test account successfully.
- Browser login returned HTTP 200 for `/auth/login` and `/auth/me`.
- Dashboard displayed the authenticated test username.
- Browser logout returned HTTP 200 and cleared both access and refresh tokens.
- Direct dashboard navigation after logout redirected to `/login`.

## Not executed

- Live multi-browser/WebSocket drift test.
- Gemini live API accuracy and P95 latency.
- Live TMDB integration.
- Precision@5 with a held-out interaction dataset.
- 50-participant or distributed WebSocket load test.
- Full Playwright component suite.

## Known warnings

- Starlette TestClient emitted a deprecation warning for its bundled HTTPX integration.
- Pydantic deprecated schema warnings were corrected in response schemas.
