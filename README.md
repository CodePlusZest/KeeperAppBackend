# KeeperApp Backend

FastAPI service for the Keeper notes application. It provides a database health check and note CRUD routes using SQLAlchemy and PostgreSQL.

## Requirements

- Python 3.10 or newer
- A reachable PostgreSQL database

## Local setup

Run these commands from the `KeeperAppBackend` directory in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and choose one configuration source:

- **Infisical:** Set all six `INFISICAL_*` values for a Universal Auth machine identity. Use the environment slug (for example, `prod`), not its display name. The identity needs permission to read secrets from the configured project, environment, and path. Store `DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, and `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` there.
- **Local development:** Leave all `INFISICAL_*` values empty and set `DATABASE_URL` and a strong `JWT_SECRET_KEY` in `.env`. This project uses Psycopg 3, so use the `postgresql+psycopg://` scheme. For Supabase, include `?sslmode=require`; URL-encode special characters in the password. Set `FRONTEND_ORIGINS` to the frontend origin, normally `http://localhost:5173`.

Do not commit `.env` or share a connection URL containing your password.

Before starting the API, verify the Infisical connection without starting FastAPI or connecting to the database:

```powershell
python test_infisical.py
```

The check prints retrieved secret names only. The API fetches settings during FastAPI startup and fails startup if Infisical cannot supply `DATABASE_URL` and `JWT_SECRET_KEY`. Restart the backend after changing Infisical secrets.

## Start the API

```powershell
uvicorn app.main:app --reload --port 8000
```

- Health check: `http://127.0.0.1:8000/api/health`
- Interactive API docs: `http://127.0.0.1:8000/docs`

## Current routes

- `GET /api/health` checks API-to-database connectivity.
- `GET /api/notes` lists notes; supports `status`, `q`, `limit`, and `offset` query parameters.
- `POST /api/notes` creates a note from a title and content.
- `GET /api/notes/{id}` retrieves one note.
- `PUT /api/notes/{id}` replaces a note's title and content.
- `PATCH /api/notes/{id}` updates supplied title, content, status, or pinned fields.
- `GET /api/notes/search?q=` searches the authenticated user's notes.
- `PATCH /api/notes/{id}/pin` toggles pin status; optionally accepts `{"pinned": true|false}`.
- `PATCH /api/notes/{id}/archive` toggles archive status; optionally accepts `{"archived": true|false}`.
- `DELETE /api/notes/{id}` permanently deletes a note.

Note IDs are UUIDs. `createdAt` and `updatedAt` are Unix timestamps in milliseconds to match the frontend note type.

## Database status

The app does not create tables at startup. Do not create tables manually. The SQLAlchemy `User` and `Note` models define the schema, and the initial migration is `migration/versions/001_Initiatal_DB_setup.py`.

Review the migration before applying it to the database:

```powershell
alembic upgrade head
alembic current
```

Create later migrations with the next numeric revision ID, review the generated file, and then apply it:

```powershell
alembic revision --autogenerate --rev-id 002 -m "describe schema change"
alembic upgrade head
```

The health check can run before migrations are applied. Note CRUD requires the tables to exist, and note creation needs authenticated user ownership before it can populate the required `user_id`.

Authentication and user-specific note access are not implemented yet. Keep this API restricted to local development until those protections are added.