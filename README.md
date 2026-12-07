# orunly

> **«орун»** (Kyrgyz) — *place*.

Map-first splitscreen platform for urban location & real estate intelligence in **Munich**, built on transparent verified open data, customizable scoring, a grounded AI advisor, and a personal hybrid listings hub.

## Key Features

- **100 % Verified Open Data (Munich):**
  - Official 25 *Stadtbezirke* polygons (`Geoportal München WFS`, `dl-de/by-2-0`)
  - **13,608 cells** of 100 m × 100 m net cold rent & living area (`Destatis Zensus 2022`, `dl-de/by-2-0`) + Bavaria VPI 2022→2026 indexed estimate
  - 2025 green space share, childcare capacity, population density, average age & single households (`Indikatorenatlas München`, `dl-de/by-2-0`)
  - Public transit connectivity from official `MVV Gesamtnetz GTFS` (`CC BY 4.0`)
  - 15-minute daily amenities from **3,933** `OpenStreetMap` POIs (`ODbL 1.0`)
- **Interactive Splitscreen Map (`MapLibre GL JS`):** District choropleths, GPU 100 m Zensus rent heatmap, hover-synced district ranking, side-by-side comparison (2–4 districts), **1 km radius analysis** with MVV travel times to Marienplatz / Hbf / TUM / LMU, and **Reverse Search filters** (`max rent`, `min green %`, `max travel time`).
- **Grounded AI Advisor (`Gemini` / `Ollama` + offline fallback):** Tool-calling chat strictly grounded in platform data with source citations and disclaimer.
- **Personal Hybrid Listings Hub:** Paste & save ads or sync your own *Suchauftrag* email alerts via IMAP (ImmoScout24, Immowelt, Kleinanzeigen, WG-Gesucht) — plotted as map pins and benchmarked against district averages.

## Quick Start

### 1. Backend + Open Data Ingestion
```bash
cd backend
uv sync
uv run python -m orunly.ingestion.cli --sources all
uv run uvicorn orunly.api.app:app --reload
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

### Full Stack (Docker + PostgreSQL/PostGIS)
```bash
docker compose up --build
```

## Documentation
- [Technical Specification (TZ.md)](docs/TZ.md)
- [Architecture Decision Records (ADR.md)](docs/ADR.md)
