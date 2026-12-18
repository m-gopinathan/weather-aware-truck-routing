# SPOTTER — Weather-Aware Truck Routing & Safety Intelligence

A production-quality full-stack web application (React + TypeScript + MapLibre GL + Django REST Framework) that recommends the safest truck route between an origin and a destination by analyzing forecasted weather at each checkpoint's ETA, truck load weight, and travel time.

- **Live Demo:** https://weather-aware-truck-routing-fronten-beige.vercel.app/
- **Walkthrough Video (Loom):** https://www.loom.com/share/b79bee2050e94cf399069bbea94301d0
- **Screenshot:** _[Add application screenshot]_

---

## Features

- **3 Genuine Route Alternatives**: Uses OpenRouteService `driving-hgv` with perpendicular via-point detours (and automatic OSRM fallback on rate limit/failure) — never fabricating routes.
- **ETA-Matched Weather Sampling**: Linearly interpolates hourly Open-Meteo forecasts (`wind_speed_10m`, `rain`, `snowfall`, `temperature_2m`, `weather_code`) at each checkpoint's exact arrival time.
- **Load-Weight Risk Escalation**: Classifies Low / Moderate / High / Severe / No Travel tiers and escalates wind risk for heavy loads (`> 30,000 lb` and `> 40,000 lb`), tracking unavailable forecast hours separately as `UNKNOWN`.
- **Tolerance-Aware Lexicographic Ranking**: Balances safety and travel time without choosing absurdly long detours for trivial gains.
- **MapLibre Control-Centre UI**: Dark charcoal 3-column desktop layout (mobile bottom sheet with `Plan / Routes / Checkpoints` tabs), WebGL checkpoint circles, interactive popups, and a 0–48h precomputed corridor weather heatmap (`Combined / Wind / Rain / Snow`) with zero network calls while scrubbing.

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite + MapLibre GL + Tailwind"] -->|GET /api/geocode| API["Django 5 + DRF"]
    UI -->|POST /api/analyze| API
    UI -->|POST /api/heatmap| API
    API --> Services["services/ (analysis, heatmap, routes_builder)"]
    Services --> Core["core/ (pure Python: risk, geometry, polyline, metrics, recommend)"]
    Services --> Routing["clients/routing/ (ors, osrm, mock)"]
    Services --> Geocode["clients/geocode/ (ors, photon)"]
    Services --> Weather["clients/openmeteo.py (batched 50-pt, 30m cache)"]
```

- `backend/core/`: Pure Python (no Django imports, no network), 100% unit-tested.
- `backend/clients/`: External I/O adapters (`routing/`, `geocode/`, `openmeteo.py`).
- `backend/services/`: Orchestration (`routes_builder.py`, `analysis.py`, `heatmap.py`).
- `backend/api/`: Thin DRF views & serializers (`AnonRateThrottle` at `60/min`).

---

## Tech Stack & External Providers

- **Frontend**: React 18, Vite, TypeScript, Tailwind CSS, `react-map-gl/maplibre`, `maplibre-gl`, `@tanstack/react-query`, `zustand`, `lucide-react`.
- **Backend**: Python 3.12, Django 5, Django REST Framework, `django-cors-headers`, `whitenoise`, `gunicorn`, `requests`, `pytest`, `ruff`, `black`.

| Provider | Purpose | Free-Tier Limits (verify current terms) | Attribution |
|---|---|---|---|
| **OpenRouteService** (`driving-hgv`) | Primary truck routing & Pelias geocoding | ~2,000 req/day, 40 req/min; `alternative_routes` capped at 100 km so via-points are used | `openrouteservice / HeiGIT` |
| **OSRM** (`router.project-osrm.org`) | Development & fallback routing (car-based × 1.12) | Public demo server is development-only; self-host for heavy production | `OpenStreetMap contributors` |
| **Photon** (`photon.komoot.io`) | Fallback geocoding autocomplete | Fair-use rate limits | `OpenStreetMap contributors` |
| **Open-Meteo** | Hourly weather forecast (14–16 day window) | Non-commercial free tier daily/burst limits | `Open-Meteo` |
| **OpenFreeMap / MapTiler** | Vector map tiles (`VITE_MAP_STYLE_URL`) | OpenFreeMap free; MapTiler free tier requires key | `OpenStreetMap contributors` + tile provider |

---

## Local Setup

### 1. Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Key `backend/.env` variables:
- `ROUTING_PROVIDER=ors` (or `osrm` / `mock`)
- `ROUTING_FALLBACKS=osrm,mock`
- `ORS_API_KEY=<your-openrouteservice-key>`
- `ORS_DAILY_LIMIT=2000`
- `ORS_TRUCK_WEIGHT_T=` / `ORS_TRUCK_HEIGHT_M=` (optional; sent to ORS only when set)
- `OSRM_URL=https://router.project-osrm.org`
- `GEOCODER=ors` (or `photon`)
- `USE_MOCKS=1` (set to `0` for live APIs; `1` uses recorded fixtures)

### 2. Frontend

```powershell
cd frontend
npm install
copy .env.example .env
```

Key `frontend/.env` variables:
- `VITE_API_URL=http://localhost:8000`
- `VITE_MAP_STYLE_URL=https://tiles.openfreemap.org/styles/liberty`

### Commands (Run, Test, Lint)

```powershell
# Backend
cd backend
.\venv\Scripts\python.exe manage.py runserver 8000
.\venv\Scripts\pytest.exe -v
.\venv\Scripts\ruff.exe check .
.\venv\Scripts\black.exe --check .

# Frontend
cd frontend
npm run dev
npm run build
npm run lint
npm run format:check
```

---

## Deployment

- **Backend (Render)**: Configured via [`render.yaml`](render.yaml) (`rootDir: backend`, `gunicorn config.wsgi --workers 2 --timeout 60`). Set `ORS_API_KEY`, `CORS_ALLOWED_ORIGINS`, and `ALLOWED_HOSTS` in the Render dashboard.
- **Frontend (Vercel)**:
  1. Import the repo in Vercel and set **Root Directory** to `frontend`.
  2. Framework preset: **Vite** (`npm run build`, output `dist`).
  3. Set `VITE_API_URL` (Render backend URL) and `VITE_MAP_STYLE_URL`.

---

## Assumptions (All 15 Design Decisions)

1. **Risk scale**: `LOW=0`, `MODERATE=1`, `HIGH=2`, `SEVERE=3`, `NO_TRAVEL=4` (`IntEnum`); thresholds live in one config block.
2. **Continuous lower-inclusive boundaries**: Wind cuts `(25, 35, 45, 55)` mph; Rain cuts `(0.10, 0.25, 0.50, 1.00 + 1e-9)` in/hr; Snow cuts `(0.5, 1.0, 2.0, 3.0 + 1e-9)` in/hr.
3. **Worst factor + load rules**: `base_level = max(wind, rain, snow)`, then load rules may only raise severity (`wind >= 55` → `NO_TRAVEL`; `45 <= wind < 55` & `load > 30,000 lb` → `NO_TRAVEL`; `35 <= wind < 45` & `load > 40,000 lb` → at least `SEVERE`), generating reasons from actual values.
4. **Weather variables & missing data**: `wind_speed_10m` (mph), `rain` (in/hr), `snowfall` (in/hr), `temperature_2m` (converted to °F), `weather_code` (description), linearly interpolated at ETA. Out-of-range ETAs are marked unavailable (`available: false`), never falling back to current weather.
5. **Unknown weather tracking**: Missing weather is tracked as `UNKNOWN` (`unknown_mi`); routes with unknown miles are flagged `INCOMPLETE` and never described as `SAFE`.
6. **Truck speed & restrictions**: ORS `driving-hgv` durations use factor `1.0`; OSRM car-based fallback durations are multiplied by `TRUCK_FACTOR = 1.12`. Guessed vehicle dimensions are never sent to ORS.
7. **Checkpoint intervals**: Auto selects `10 mi` (`< 150 mi`), `25 mi` (`150–500 mi`), or `50 mi` (`> 500 mi`); user can override with `10 / 25 / 50`. Mile `0` and destination are always included with no duplicates.
8. **Geometry-based ETA interpolation**: OSRM uses per-coordinate annotations; ORS uses step `way_points` distance/duration anchors interpolated proportionally to haversine distance.
9. **Midpoint segment ownership**: Each checkpoint owns the stretch halfway to its neighbours; `miles_by_level` (including `UNKNOWN`) sums to `distance_mi` exactly; `avg_risk` is distance-weighted over known miles only.
10. **Lexicographic ranking with tolerance**: Key `(no_travel_bucket, round(severe/tol), round(high/tol), round(avg_risk, 1), duration_s)` with `tol = max(2.0, 1% of shortest route)`. Routes with `no_travel_mi > 0` are marked `UNSAFE` and never preferred over viable routes; `all_blocked=true` flags when all routes have No Travel segments.
11. **Three routes without fabrication**: Uses `routes_builder.py` perpendicular via-point detours (`clamp(10% * dist, 15, 60)` mi, `radiuses=-1`, `1.5x`/`0.6x` retries, `< 80%` overlap, `<= 1.5x` shortest distance), emitting a notice if `< 3` distinct routes exist.
12. **48-hour heatmap axis**: Precomputed for hours `0..48` from `t0 = departure` floored to the hour (`h0..h48`, `w0..w48`, `r0..r48`, `s0..s48`, `-1` for unavailable), so dragging the slider makes zero network requests.
13. **Batched weather retrieval**: Multi-coordinate Open-Meteo calls in chunks of 50, up to 4 threads, timeouts, max 2 retries with backoff, cached 30 min.
14. **Provider resilience & caching**: `ROUTING_PROVIDER` falls back through `ROUTING_FALLBACKS` with a user-visible notice; routing cached 6h (4-decimal waypoints), geocoding 24h; ORS daily counter warns at 80% of `ORS_DAILY_LIMIT`.
15. **UTC/Local timestamps**: Frontend converts `datetime-local` to UTC ISO8601; API returns UTC ISO8601; UI displays viewer's local time with timezone label.

---

## Worked Ranking Example

Suppose Route 1 is `300 mi` (`300 min`) and Route 2 is `320 mi` (`325 min`), so `tol = max(2.0, 0.01 * 300) = 3.0 mi`:
- If Route 1 has `1.2 mi` Severe (`round(1.2 / 3.0) = 0`) and Route 2 has `0.0 mi` Severe (`round(0.0 / 3.0) = 0`), with equal High miles and `avg_risk`, **Route 1 wins** on shorter travel time (`300 min vs 325 min`).
- If Route 1 has `12.0 mi` Severe (`round(12.0 / 3.0) = 4`), **Route 2 wins** (`"Lowest Severe weather exposure (0.0 mi vs 12.0 mi)"`) despite being 25 minutes slower.

---

## API Reference

- `GET /api/health/` → `{"status": "ok"}`
- `GET /api/geocode/?q=Dallas` → `[{"label": "...", "lat": 32.7767, "lng": -96.7970}]`
- `POST /api/analyze/`
  Sample request (Dallas, TX → Nashville, TN, tomorrow 06:00 local / `12:00Z`, 45,000 lb):
  ```json
  {
    "origin": {"label": "Dallas, TX, United States", "lat": 32.7767, "lng": -96.7970},
    "destination": {"label": "Nashville, TN, United States", "lat": 36.1627, "lng": -86.7816},
    "departure": "2026-12-18T12:00:00Z",
    "load_lb": 45000,
    "interval": "auto"
  }
  ```
- `POST /api/heatmap/` → `{"start": "...", "hours": 49, "unavailable_hours": [], "geojson": {...}}`

---

## Known Limitations & Future Work

- **Limitations**: Routes are not guaranteed compliant with all commercial truck restrictions (bridge heights, hazmat, weight limits); OSRM fallback is car-based (`1.12x` duration); no FMCSA Hours-of-Service rest breaks modeled; uses 10 m sustained wind rather than gusts; forecast limited to ~14–16 days; free-tier API limits and Render cold starts apply.
- **Future Work**: Commercial truck routing (HERE or TomTom Truck API), traffic- and HOS-aware ETAs, and wind-gust (`wind_gusts_10m`) / road-surface icing risk.

---

## Loom Walkthrough Outline (~7 Minutes)

1. **Trip Entry (1 min)**: Enter `Dallas, TX` → `Nashville, TN`, tomorrow `06:00` local, `45,000 lb`, `Auto` interval; click **Generate Routes**.
2. **Load-Weight Rules Demo (1.5 min)**: Open a windy checkpoint popup showing `base_level` vs load-adjusted `level` and real-value reason; change load from `20,000 lb` to `45,000 lb` and observe escalation.
3. **48h Heatmap & Slider (1.5 min)**: Switch between `Combined / Wind / Rain / Snow` layers and scrub the 0–48h slider (noting zero network requests in DevTools Network tab).
4. **Code Tour (2 min)**: Walk through `core/risk.py`, `core/geometry.py` (ORS step-anchor vs OSRM ETA interpolation), `core/metrics.py` (midpoint stretches + `UNKNOWN`), and `core/recommend.py` (tolerance bucketing).
5. **Assumptions & Limitations (1 min)**: Summarize provider fallback, truck-compliance caveat, and 14-day forecast window.
