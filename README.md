# Expedition Backend (FastAPI)

A small backend service for expedition management with roles (`chief`, `member`), expedition lifecycle, invitations, and WebSocket events.

## Features

- JWT auth (`/auth/register`, `/auth/login`)
- Models:
  - `User`
  - `Expedition`
  - `ExpeditionMember`
- Allowed status transitions:
  - `draft -> ready`
  - `ready -> active`
  - `active -> finished`
- Invitation rules:
  - only users with role `member` can be invited
  - duplicate invitation to the same expedition is forbidden
  - only invited user can confirm participation
  - only `invited -> confirmed` transition is allowed
- WebSocket `/ws/expeditions?token=...`:
  - `member_invited`
  - `member_confirmed`
  - `expedition_status`
  - events are visible only to users who are expedition `chief` or members

## Local Run

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
Copy-Item env.sample .env
alembic upgrade head
uvicorn app.main:app --reload
```

API: `http://127.0.0.1:8000`
Swagger: `http://127.0.0.1:8000/docs`

## Alembic Migrations

```powershell
alembic upgrade head
alembic downgrade -1
alembic revision -m "your_migration_name"
```

## Environment Variables

Project includes:
- `env.sample` - template of environment variables
- `.env` - local runtime values

Keys:
- `SECRET_KEY`
- `ALGORITHM`
- `ACCESS_TOKEN_EXPIRE_MINUTES`
- `DATABASE_URL`

## Tests

```powershell
pytest -q
```

## Docker

Run API:

```powershell
docker compose up --build
```

Run tests in container:

```powershell
docker compose --profile tests run --rm tests
```

## Main Endpoints

- `POST /auth/register`
- `POST /auth/login` (form-data: `username`, `password`, `grant_type=password`)
- `POST /expeditions`
- `GET /expeditions`
- `GET /expeditions/{id}`
- `POST /expeditions/{id}/invite`
- `POST /expeditions/{id}/confirm`
- `POST /expeditions/{id}/status`
- `WS /ws/expeditions?token=<jwt>`

## Database Note

By default, SQLite is used (`expeditions.db`) via `DATABASE_URL`.
