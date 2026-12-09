# Coaching Enquiry & Status Tracker

Full-stack Coaching Enquiry & Status Tracker built with **FastAPI + Pydantic v2 + Turso (libSQL)** on the backend and **React + TypeScript + Vite** on the frontend.

## Features

- `POST /enquiries` — Create a coaching enquiry (`201 Created`, initial status `new`, strict Pydantic validation)
- `GET /enquiries` — List enquiries filtered by `status` and/or `city` (case-insensitive substring match, empty query parameters normalized safely)
- `PATCH /enquiries/{id}/status` — Transition enquiry status (`new`, `contacted`, `demo_booked`, `closed`, `lost`) with `404` on unknown IDs
- Uniform JSON error envelope (`{ "error": { "code", "message", "details" } }`) across validation, HTTP, and unexpected errors
- Environment-based configuration via `.env` (`pydantic-settings` in backend, `VITE_API_BASE_URL` in frontend) with zero hardcoded secrets
- React UI with pipeline counts, enquiry creation form (client + server field error mapping), status & city filters, and explicit loading, empty, and error states

## Project Structure

```text
├── backend/
│   ├── .env.example
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── app/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── errors.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── repository.py
│   │   ├── schemas.py
│   │   └── routers/enquiries.py
│   └── tests/test_enquiries.py
└── frontend/
    ├── .env.example
    ├── package.json
    └── src/
        ├── api/enquiries.ts
        ├── components/
        ├── types/enquiry.ts
        └── test/App.test.tsx
```

## Setup & Run Steps

### 1. Backend Setup (FastAPI)

```bash
cd backend
cp .env.example .env
# On Windows PowerShell: Copy-Item .env.example .env

python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend environment variables (`backend/.env`):
- `APP_NAME` — FastAPI service title
- `APP_ENV` — `development` | `test` | `production`
- `API_HOST` / `API_PORT` — Bind host/port
- `TURSO_DATABASE_URL` — Turso database URL (`libsql://...` or `https://...`, required)
- `TURSO_AUTH_TOKEN` — Turso database auth token (required for `libsql://` / `https://`)
- `TURSO_TIMEOUT_SECONDS` — HTTP pipeline timeout in seconds (default `10.0`)
- `CORS_ORIGINS` — Comma-separated allowed origins (default `http://localhost:5173,http://127.0.0.1:5173`)
- `LOG_LEVEL` — Logging verbosity (`INFO`)

Run backend tests:
```bash
cd backend
pytest -v
```

### 2. Frontend Setup (React + Vite)

```bash
cd frontend
cp .env.example .env
# On Windows PowerShell: Copy-Item .env.example .env

npm install
npm run dev
```

Frontend environment variables (`frontend/.env`):
- `VITE_API_BASE_URL` — Backend API base URL (default `http://127.0.0.1:8000`)

Run frontend tests & production build:
```bash
cd frontend
npm test
npm run build
```

## Quick Sample Requests

### Create Enquiry (`POST /enquiries`)
```bash
curl -X POST http://127.0.0.1:8000/enquiries \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Aarav Sharma",
    "email": "aarav@example.com",
    "phone": "+91 98765 43210",
    "city": "Bengaluru",
    "course_interest": "System Design",
    "notes": "Prefers weekend batch"
  }'
```

### List & Filter Enquiries (`GET /enquiries`)
```bash
curl "http://127.0.0.1:8000/enquiries"
curl "http://127.0.0.1:8000/enquiries?status=new&city=Bengaluru"
```

### Update Status (`PATCH /enquiries/{id}/status`)
```bash
curl -X PATCH http://127.0.0.1:8000/enquiries/1/status \
  -H "Content-Type: application/json" \
  -d '{"status": "demo_booked"}'
```

## Deploy on Render (Docker)

This repository includes a multi-stage full-stack [Dockerfile](Dockerfile) at the repo root (building the React frontend and serving it alongside FastAPI) plus [render.yaml](render.yaml) (`runtime: docker`) and an API-only [backend/Dockerfile](backend/Dockerfile).

### Option A: Single Docker Web Service (Recommended)
1. In Render Dashboard, create a **Web Service** (`runtime: Docker`) pointing to the repo root (or use **New + → Blueprint** to import `render.yaml`).
2. Render automatically builds `./Dockerfile` (listening on `$PORT`, health check `/health`) and serves both the React UI at `/` and the API at `/enquiries`.
3. Set the required environment variables in Render:
   - `TURSO_DATABASE_URL`: your `libsql://...turso.io` URL
   - `TURSO_AUTH_TOKEN`: your Turso auth token

### Build & Run Docker Locally
```bash
docker build -t coaching-enquiry .
docker run --rm -p 8000:8000 --env-file backend/.env coaching-enquiry
```
