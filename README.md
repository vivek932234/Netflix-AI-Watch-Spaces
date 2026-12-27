# Netflix AI Watch Spaces

FastAPI, PostgreSQL, SQLAlchemy, React, and native WebSocket implementation of the Netflix AI Watch Spaces PRD.

## Prerequisites

- Windows or Linux
- Python 3.10+
- Node.js 20+
- PostgreSQL 16+

## Local setup

Backend:

```powershell
cd backend
if (!(Test-Path .env)) { Copy-Item .env.example .env }
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe -m alembic upgrade head
venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The `.env` copy is conditional so this setup does not overwrite an existing
configuration. Review `.env.example` and edit the local `backend/.env` only
when needed; never commit real credentials.

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

Configure real secrets only in `backend/.env`:

- `DATABASE_URL`
- `SECRET_KEY`
- `TMDB_API_READ_ACCESS_TOKEN`
- `GEMINI_API_KEY`
- `ADMIN_EMAIL`

## Docker

Set `POSTGRES_PASSWORD` in the shell or a local, untracked Compose environment
file before starting Docker Compose. Compose intentionally has no default
database password. Ensure `backend/.env` exists and contains the application
settings before launching.

```powershell
docker compose up --build
```

The Compose configuration starts PostgreSQL, FastAPI, and the built React application.

## Tests

```powershell
cd backend
venv\Scripts\python.exe -m pytest -q
```

```powershell
cd frontend
npm.cmd run build
```

## Migrations

```powershell
cd backend
venv\Scripts\python.exe -m alembic upgrade head
venv\Scripts\python.exe -m alembic downgrade -1
```

## API documentation

FastAPI provides interactive documentation at `http://127.0.0.1:8000/docs`.

The checked-in [API and WebSocket reference](./API_REFERENCE.md) inventories
all registered endpoints and event types. Additional project documents:

- [Architecture overview](./ARCHITECTURE.md)
- [Database schema and migration notes](./DATABASE_SCHEMA.md)
- [PRD compliance matrix and prioritized roadmap](./PRD_COMPLIANCE_MATRIX.md)
- [Performance report and measurement limits](./PERFORMANCE_REPORT.md)
- [Engineering retrospective](./RETROSPECTIVE.md)
- [Test report](./TEST_REPORT.md)
- [Implementation report](./IMPLEMENTATION_FINAL_REPORT.md)
- [Autonomous development progress](./AUTONOMOUS_DEVELOPMENT_PROGRESS.md)

The sample timeline can be seeded from `backend` with
`venv\Scripts\python.exe -m scripts.seed_demo`. The seed script is intended to
be repeatable and does not reset or delete existing data.
