# orunly

> **«орун»** (Kyrgyz) — *place*.

Map-first urban location & real estate intelligence platform with transparent open data, customizable scoring, and an AI advisor grounded strictly in verified metrics. First target city: **Munich**.

## Architecture

- **Backend (`backend/`)**: Python + FastAPI modular monolith (`api -> services -> domain <- adapters`), PostgreSQL + PostGIS, Alembic, structured JSON logging, strict typing (`pyright`), linting (`ruff`).
- **Frontend (`frontend/`)**: Next.js + TypeScript + Tailwind CSS + MapLibre GL JS, EN/DE i18n, light & dark themes, Open Sans typography.
- **Data Sources**: Open Data München (`dl-de/by-2-0`), Zensus 2022 100m grid (`dl-de/by-2-0`), MVV GTFS (`CC BY 4.0`), OpenStreetMap (`ODbL 1.0`), plus optional local hybrid import of user email alerts (*Suchauftrag*).

See [docs/TZ.md](docs/TZ.md) for the full specification.

## Quick Start

### Backend
```bash
cd backend
uv sync
uv run uvicorn orunly.api.app:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Full Stack (Docker)
```bash
docker compose up --build
```
