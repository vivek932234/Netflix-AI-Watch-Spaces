# Database Schema

PostgreSQL is the persistent store. SQLAlchemy model files are under `backend/app/models/`; Alembic revisions under `backend/alembic/versions/` define the deployed schema.

## Entity overview

```text
users 1 ── * watch_space_participants * ── 1 watch_spaces * ── 0..1 titles
  │                    │                         │                  ├── * timeline_events
  │                    │                         │                  ├── * subtitle_tracks
  │                    │                         │                  └── * narrative_variations
  │                    │                         ├── * chat_messages
  │                    │                         ├── * ai_questions
  │                    │                         └── 0..1 session_analytics
  ├── * refresh_tokens
  └── * interactions * ── 1 titles

narrative_variations 1 ── * variation_options 1 ── * variation_votes
```

## Tables and purpose

| Table | Model | Key fields / constraints | Purpose |
|---|---|---|---|
| `users` | `user.py` | unique email; role, password hash, locale/genre preferences | User identity and authorization |
| `titles` | `title.py` | unique nullable TMDB ID; name, metadata, runtime, media references | Local content catalog |
| `watch_spaces` | `watch_space.py` | invite code, host/title FKs, state/settings, start/end timestamps | Room lifecycle |
| `watch_space_participants` | `watch_space_participant.py` | room/user FKs, join/leave timestamps | Membership, presence history, co-watch evidence |
| `timeline_events` | `timeline_event.py` | title FK, second offset, type, JSONB payload, title/time index | Authored structured scene/trivia/glossary data |
| `chat_messages` | `chat_message.py` | room/user FKs, body, timestamp | Persistent room chat |
| `refresh_tokens` | `refresh_token.py` | user FK, token hash, expiry/revocation metadata | Rotating refresh sessions without storing raw tokens |
| `interactions` | `interaction.py` | user/title FKs, seconds, completion, rating, JSONB co-watch IDs | Recommendation input |
| `subtitle_tracks` | `subtitle_track.py` | title, language, track, version, path/active state | Versioned subtitle references |
| `narrative_variations` | `narrative_variation.py` | title/timestamp, prompt/label and options | Pre-authored variation choices |
| `variation_votes` | `narrative_variation.py` | variation/room/user/option relationships and uniqueness | One participant vote per voting session |
| `ai_questions` | `ai_activity.py` | room/user, timestamp, question/answer, source IDs | AI activity and analytics |
| `session_analytics` | `session_analytics.py` | room, duration, participant peak and activity counts | End-of-session summary |

## Migration and consistency

- The latest additive migration in this audit is `20261227_04_session_start_timestamp.py`, adding `watch_spaces.started_at`; it does not delete room data.
- The previous schema audit corrected model index/constraint declarations to match PostgreSQL. At that checkpoint, `alembic check` reported no pending schema drift and `alembic current` matched `alembic heads`.
- ORM auto-creation is not run during application startup. Apply Alembic migrations explicitly before launching the API.
- Tests use an isolated in-memory SQLite database. PostgreSQL-specific JSONB is adapted for those tests; passing SQLite tests does not replace a live PostgreSQL integration test.

## Integrity and limitations

- Foreign keys and unique constraints enforce core referential integrity; PostgreSQL migration output is the authority for deployed details.
- `co_watch_user_ids` is JSONB for compact interaction metadata. Recommendation ranking now derives eligible co-watchers from shared room membership rather than trusting this client-originated field.
- Subtitle files are currently local-file references, not durable object-storage records.
- `session_analytics.trivia_events` is not reconciled against an implemented trivia-delivery event log; do not treat it as a verified count.
- There is no separate audit-event table or event-sourcing log. Chat, AI questions, interactions, participants, and room state persist in their domain tables.

## Safe schema commands

From `backend`:

```powershell
venv\Scripts\python.exe -m alembic current
venv\Scripts\python.exe -m alembic heads
venv\Scripts\python.exe -m alembic check
venv\Scripts\python.exe -m alembic upgrade head
```

Do not reset or drop a non-test database to apply migrations.
