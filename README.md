# Weather-Aware Truck Routing

A full-stack web application (React + TypeScript + Django REST Framework) that helps truck drivers pick the safest route based on forecasted weather along the route at each checkpoint's ETA, load weight, and travel time.

- **Live Demo:** _[Add Vercel + Render URL]_
- **Walkthrough Video (Loom):** _[Add Loom link]_
- **Screenshot:** _[Add application screenshot]_

---

## What It Does

1. **Geocoded Trip Input**: Autocomplete origin and destination (US & Canada), departure date/time (within the 14-day forecast window), truck load weight (`1–80,000 lb`), and checkpoint interval (`Auto`, `10`, `25`, or `50` miles).
2. **3 Distinct Route Options**: Fetches driving alternatives from Mapbox Directions and probes ±20 mi perpendicular midpoint detours when fewer than 3 distinct routes are returned.
3. **ETA-Aware Weather Sampling**: Interpolates hourly Open-Meteo forecasts (`wind_speed_10m`, `rain`, `snowfall`) at the truck's estimated arrival time at every checkpoint.
4. **Load-Aware Risk Classification**: Evaluates Low / Moderate / High / Severe / No Travel tiers and applies truck load-weight escalations.
5. **Tolerance-Aware Recommendation**: Ranks routes by No Travel miles, Severe miles, High miles, distance-weighted average risk, and duration.
6. **Interactive Map & 48-Hour Heatmap**: Renders risk-colored route polylines, WebGL checkpoint circles with popups, clickable route summaries, a virtualized checkpoint table, and a 0–48h precomputed corridor weather heatmap slider.

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite + Mapbox GL"] -->|GET /api/geocode| API["Django 5 + DRF"]
    UI -->|POST /api/analyze| API
    UI -->|POST /api/heatmap| API
    API --> Services["services/ (analysis, heatmap)"]
    Services --> Core["core/ (pure Python: risk, geometry, metrics, recommend, polyline)"]
    Services --> Clients["clients/ (mapbox, openmeteo, mock)"]
    Clients --> Mapbox["Mapbox Geocoding & Directions"]
    Clients --> OpenMeteo["Open-Meteo Forecast API (30m LocMemCache)"]
```

- `backend/core/`: Pure Python (no Django, no network), 100% unit-tested.
- `backend/clients/`: External I/O only (`mapbox.py`, `openmeteo.py`, `mock.py`).
- `backend/services/`: Orchestration (`analysis.py`, `heatmap.py`).
- `backend/api/`: Thin DRF views & serializers (`AnonRateThrottle` at `60/min`).

---

## Local Setup

### 1. Backend (Django)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env`:
- Set `USE_MOCKS=1` to run with recorded fixtures (no API keys required), **or** set `USE_MOCKS=0` and provide `MAPBOX_TOKEN=<your-mapbox-token>`.

Run server and tests:
```powershell
python manage.py runserver 8000
pytest -v
ruff check .
black --check .
```

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
copy .env.example .env
```

Edit `frontend/.env`:
```env
VITE_API_URL=http://localhost:8000
VITE_MAPBOX_TOKEN=<your-public-mapbox-token>
```

Run dev server and checks:
```powershell
npm run dev
npm run build
npm run lint
npm run format:check
```

---

## Deployment

- **Backend (Render)**: Configured via [`render.yaml`](render.yaml) (`rootDir: backend`, `gunicorn config.wsgi --workers 2 --timeout 60`). Set `MAPBOX_TOKEN`, `CORS_ALLOWED_ORIGINS`, and `ALLOWED_HOSTS` in the Render dashboard.
- **Frontend (Vercel)**:
  1. Import the repository in Vercel and set **Root Directory** to `frontend`.
  2. Framework preset: **Vite** (`npm run build`, output directory `dist`).
  3. Add environment variables `VITE_API_URL` (your Render backend URL) and `VITE_MAPBOX_TOKEN`.

---

## Assumptions (Design Decisions)

1. **Continuous lower-inclusive boundaries**: A value maps to the highest tier whose lower bound is `<= value`. Wind cuts: `(25, 35, 45, 55)` mph; Rain cuts: `(0.10, 0.25, 0.50, 1.00 + 1e-9)` in/hr (so No Travel is strictly `> 1.00`); Snow cuts: `(0.5, 1.0, 2.0, 3.0 + 1e-9)` in/hr (so No Travel is strictly `> 3.0`).
2. **Worst factor wins + load rules**: `level = max(wind, rain, snow)`, then load rules apply: wind `>= 55` mph → No Travel for any load; wind `45–54` mph and load `> 30,000 lb` → No Travel; wind `35–44` mph and load `> 40,000 lb` → escalated to at least Severe.
3. **Auto checkpoint interval**: `10 mi` if route `< 150 mi`; `25 mi` if `150–500 mi`; `50 mi` if `> 500 mi`.
4. **Endpoints always sampled**: Mile `0` and the destination are always included as checkpoints.
5. **Midpoint stretch ownership**: Each checkpoint owns the stretch halfway to its neighbours (first starts at `0`, last ends at `total_mi`), so segment lengths sum to `total_mi` exactly.
6. **Ranking hierarchy**: Routes are ranked by: (1) No Travel miles, (2) Severe miles, (3) High miles, (4) distance-weighted average risk (`0–4`), (5) travel duration.
7. **Tolerance bucketing**: Miles are bucketed using `tol = max(2.0, 1% of shortest route's miles)` via `round(miles / tol)` before comparing, and `avg_risk` is rounded to 1 decimal place, preventing minor weather differences from picking an absurdly long detour.
8. **Weather at ETA**: Hourly Open-Meteo values (`wind_speed_10m` in mph, `rain` and `snowfall` in in/hr, `timezone=UTC`) are linearly interpolated between surrounding hours; `null` values are treated as `0`.
9. **Truck speed adjustment**: Car-based Mapbox durations are multiplied by `TRUCK_FACTOR = 1.12`.
10. **All-blocked fallback**: If all routes contain No Travel miles, the API still returns the route with the least No Travel miles and sets `all_blocked: true` so the UI displays a red "consider delaying departure" banner.
11. **Precomputed 48h heatmap**: The heatmap time axis covers hours `0..48` from the departure hour; all 49 hours are precomputed server-side in a single GeoJSON response so dragging the slider makes zero network calls.
12. **14-day forecast window & timezones**: Departure must fall within `[now, now + 14 days]` (Open-Meteo range), otherwise HTTP 400 is returned. The frontend sends UTC ISO8601 timestamps and displays local times clearly labeled.

---

## How Recommendation Works (Worked Example)

Suppose Route A is `300 mi` (5h 00m) and Route B is `320 mi` (5h 25m):
- Tolerance: `tol = max(2.0, 0.01 * 300) = 3.0 mi`.
- Route A has `0` No Travel mi, `1.2` Severe mi (`round(1.2 / 3.0) = 0`), `10` High mi (`round(10 / 3.0) = 3`), `avg_risk = 0.8`.
- Route B has `0` No Travel mi, `0.0` Severe mi (`round(0.0 / 3.0) = 0`), `10` High mi (`round(10 / 3.0) = 3`), `avg_risk = 0.8`.
- Because `1.2 mi` of Severe risk is within the `3.0 mi` tolerance, both routes tie on Severe, High, and average risk; **Route A wins** on shorter travel time (`5h 00m` vs `5h 25m`).
- If Route A instead had `12.0 mi` of Severe risk (`round(12.0 / 3.0) = 4`), **Route B wins** (`"Lowest Severe miles among the options"`) despite being 25 minutes slower.

---

## API Reference

- `GET /api/health/` → `{"status": "ok"}`
- `GET /api/geocode/?q=<query>` → `[{"label", "lat", "lng"}]` (up to 5 results)
- `POST /api/analyze/` → `{ "routes": [...], "recommendation": { "best_id", "ranking", "reason", "all_blocked" } }`
- `POST /api/heatmap/` → `{ "start", "hours": 49, "geojson": FeatureCollection }`

---

## Known Limitations

- Travel durations use car-based Mapbox routing scaled by `1.12` rather than commercial truck-specific speed profiles or bridge/clearance restrictions.
- Does not model FMCSA Hours-of-Service (HOS) mandatory rest breaks into checkpoint ETAs.
- Uses 10 m sustained wind speed (`wind_speed_10m`) rather than peak wind gusts.
- Forecast horizon is limited to Open-Meteo's 14-day window.

## Future Work

- Commercial truck routing (HERE Truck Routing API) with bridge heights, hazmat, and weight restrictions.
- Traffic-aware and HOS-break-adjusted checkpoint ETAs.
- Peak wind gust (`wind_gusts_10m`) and road surface temperature / black-ice risk scoring.
