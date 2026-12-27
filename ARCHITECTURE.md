# Architecture — Netflix AI Watch Spaces

## System summary

This repository implements a single-deployment React and FastAPI application backed by PostgreSQL. HTTP requests use JSON and bearer-token authentication; each Watch Space also has an authenticated WebSocket for room presence, chat, moderation, and playback state.

```text
React SPA (Vite)
  ├─ REST / JSON + Authorization: Bearer <access-token>
  └─ WebSocket /ws/watch-spaces/{room_id}?token=<access-token>
       |
FastAPI application
  ├─ auth, catalog, Watch Spaces, chat, timeline/subtitles
  ├─ recommendations, analytics, narrative variations
  ├─ WebSocket connection manager (in-process)
  └─ TMDB and Gemini service adapters
       |
PostgreSQL / SQLAlchemy / Alembic
       └─ local subtitle assets under the configured upload directory
```

## Code map

| Layer | Implementation |
|---|---|
| React routes and dashboard | `frontend/src/App.jsx`, `frontend/src/pages/` |
| API client and auth state | `frontend/src/services/api.js`, `frontend/src/context/AuthContext.jsx` |
| Room/player/chat UI | `frontend/src/pages/WatchRoomDetails.jsx`, `frontend/src/components/VideoPlayer.jsx`, `frontend/src/components/ChatPanel.jsx` |
| FastAPI startup and router registration | `backend/app/main.py` |
| REST endpoints | `backend/app/routers/` |
| JWT and role dependencies | `backend/app/core/security.py`, `backend/app/core/dependencies.py` |
| Database connection and models | `backend/app/database/connection.py`, `backend/app/models/` |
| Recommendation ranking | `backend/app/services/recommendation_service.py` |
| Timeline-grounded Q&A | `backend/app/services/ai_qa_service.py`, `backend/app/routers/ai_qa.py` |
| WebSocket state/fan-out | `backend/app/routers/websocket.py`, `backend/app/services/websocket_manager.py` |
| Schema changes | `backend/alembic/` |

## Main request flows

### Authentication

Registration and login normalize email addresses and return short-lived JWT access tokens plus refresh tokens. Refresh tokens are stored as hashes, rotated on refresh, and invalidated on logout. The frontend stores the current tokens and attaches the access token to API requests. Server-side dependencies validate identity and role; protected pages are an additional UX gate, not the authorization boundary.

### Watch Space lifecycle

An authenticated user creates a room. The creator is recorded as host and as the first participant; the API issues a unique invite code. Joining validates the room state, lock, and participant limit and creates a participant record. The room detail, start/end, leave, chat-history, and analytics endpoints check membership or host ownership as appropriate.

### WebSocket handshake and events

The client connects to `/ws/watch-spaces/{room_id}?token=<JWT>`. The server validates the JWT, room state, and active participant record before accepting the socket. Events are scoped to one room by an in-memory connection manager. Host-only playback and moderation commands are checked again for each event. Reconnecting sockets reuse persisted membership; explicit leave changes the participant record.

The manager is process-local. Running multiple API workers or replicas would require shared pub/sub and distributed room-state coordination; the current deployment is suitable for a single process, not a horizontally scaled service.

### AI Q&A

The room AI route validates the caller's active membership, finds timeline entries for the selected title at or before the supplied playback position, and passes structured events to the AI service. The service builds a constrained context, calls Gemini when configured, filters returned source IDs against retrieved event IDs, and returns source event references. This is structured metadata retrieval, not embedding/vector retrieval. A live external model answer, hallucination rate, and latency target have not been independently measured in this environment.

### Recommendations and analytics

Interactions are persisted per user/title. The recommendation service scores catalog candidates using genre affinity, interaction completion/watch time/rating, catalog rating/poster metadata, and co-watch signals derived from shared Watch Space participants. It excludes titles with an existing user interaction where possible. This is a deterministic hybrid heuristic; it is not a trained machine-learning model. Analytics aggregate persisted room timestamps, participant records, chat, and AI activity. Trivia surfaced-count reconciliation is not complete.

## Persistence and migrations

PostgreSQL is the source of truth. SQLAlchemy models cover users, titles, timeline events, rooms and participants, chat, refresh tokens, interactions, subtitle tracks, narrative variations/votes, AI questions, and session analytics. Alembic migrations are authoritative; application startup does not create tables automatically. The schema and current migration notes are in [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md).

## Deployment and configuration

The backend reads configuration from environment variables / `backend/.env`; secrets must not be committed. Docker Compose requires an explicitly supplied database password instead of a built-in default. The frontend is served by Nginx in the container setup. See [README.md](./README.md) for safe setup instructions and [docker-compose.yml](./docker-compose.yml) for the deployment shape.

## Current constraints and design decisions

- The application is a single-operator/local demonstration, not a multi-tenant production service.
- WebSocket connections and playback state are in process memory; PostgreSQL persists room and chat data, but there is no distributed event broker.
- Video delivery uses configured/local or external media URLs; this project does not provide Netflix content, CDN delivery, or DRM.
- TMDB supplies catalog metadata; Gemini is the hosted LLM integration. Both require valid external credentials for live calls.
- No vector database, embeddings, or semantic index is implemented.
- Subtitle upload/version logic exists, but uploaded files use local storage and do not establish production-grade object-storage durability.
- `GET /health` checks application liveness; `/health/database` checks PostgreSQL. There is no separate distributed WebSocket gateway health probe.
