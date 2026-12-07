# Architecture Decision Records (ADR) — orunly

## ADR-001: Modular Monolith with Hexagonal Boundaries
- **Status:** Accepted
- **Context:** Portfolio-grade platform that must be easy to deploy (`docker compose up`) yet extensible along cities, data sources, metrics, and LLM providers.
- **Decision:** Single FastAPI backend organized into strict internal modules (`domain`, `scoring`, `packs`, `ingestion`, `geo`, `ai`, `api`, `core`) with `domain` forbidden from importing outer layers (enforced by `tests/test_architecture.py`).

## ADR-002: Open Data First + Hybrid Personal Listing Import
- **Status:** Accepted
- **Context:** Major German listing portals (ImmoScout24, Immowelt) prohibit automated scraping in their Terms of Use, while Mikrozensus 2026 is a 1 % sample without 100m district grids.
- **Decision:**
  1. Build the citywide map, 100m heatmap, and district indicators strictly on verified open data: Geoportal München WFS (`dl-de/by-2-0`), Destatis Zensus 2022 100m grid (`dl-de/by-2-0`), Indikatorenatlas München 2025 (`dl-de/by-2-0`), MVV GTFS (`CC BY 4.0`), and OpenStreetMap (`ODbL 1.0`).
  2. Transparently complement Zensus 2022 (*Bestandsmieten*) with a Bavaria VPI Nettokaltmieten 2022→2026 indexed estimate (`estimate`) and a personal **Listings Hub** supporting user-pasted ads (`F-15`) and local IMAP *Suchauftrag* email sync.

## ADR-003: Grounded AI Advisor with Read-Only Tool Calling & Graceful Degradation
- **Status:** Accepted
- **Context:** LLMs hallucinate local rent prices and transit numbers when answering from parametric memory.
- **Decision:** `LocationAdvisor` exposes strictly read-only platform tools (`search_regions`, `get_region_metrics`, `rank_regions_by_profile`, `compare_regions`, `geocode_address`) over an OpenAI-compatible `LLMProvider` (Gemini or local Ollama). When no API key is set or quota is exhausted, the advisor degrades gracefully to a deterministic tool-backed response with source citations and a mandatory non-advisory disclaimer.

## ADR-004: Map-First Splitscreen UX with MapLibre GL JS
- **Status:** Accepted
- **Context:** Floating multi-panel overlays obscure the map canvas when exploring metrics, filters, and listings simultaneously.
- **Decision:** Use a calm editorial splitscreen workspace: a fixed-width scrollable dashboard on the left (`Explore`, `AI Advisor`, `Check Listing` with hover-synced district cards, custom weight sliders, and reverse filters) paired with an uncluttered full-height MapLibre GL map on the right featuring district choropleths, a 13,608-cell 100m GPU rent heatmap, 1 km radius analysis, and saved listing pins.
