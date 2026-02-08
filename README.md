# CTA Bus Tracker Scripts

A suite of Python CLI tools for the [Chicago CTA Bus Tracker API](https://www.transitchicago.com/developers/bustracker/). Look up routes, find your nearest bus stop, check arrival times, track buses in real time, and view service alerts — all from the terminal.

**No external dependencies.** Everything uses the Python standard library (3.10+).

## Setup

1. **Get an API key** from [CTA Bus Tracker](https://www.ctabustracker.com/home). Create an account, request a key, and CTA will email you a 25-character alphanumeric key.

2. **Clone / copy** this folder anywhere on your machine.

3. **Configure your API key** (pick one method):

   **Option A — `.env` file (recommended):**
   ```bash
   cd CTA_scripts
   cp .env.example .env
   ```
   Then edit `.env` and paste in your key:
   ```
   CTA_API_KEY=your_25_character_key_here
   ```

   **Option B — environment variable:**
   ```bash
   export CTA_API_KEY="your_key_here"
   ```

   **Option C — pass it every time:**
   ```bash
   python cta.py --key YOUR_API_KEY <command>
   ```

   The key is resolved in priority order: `--key` flag → `CTA_API_KEY` env var → `.env` file.

4. **Run commands** from inside the `CTA_scripts` directory:
   ```bash
   cd CTA_scripts
   python cta.py <command>
   ```

> **Note:** The `.env` file is git-ignored so your key won't accidentally get committed.

## Commands

### `routes` — List all bus routes

```bash
python cta.py routes
```

Output:
```
     1  Bronzeville/Union Station
     2  Hyde Park Express
     3  King Drive
   ...
```

### `search` — Search routes by name or number

```bash
python cta.py search madison
```

Output:
```
    20  Madison
   X20  Madison Express (Temp)
```

### `directions` — Show directions served by a route

```bash
python cta.py directions 20
```

Output:
```
  Eastbound
  Westbound
```

### `stops` — List stops for a route + direction

```bash
python cta.py stops 20 Eastbound
```

Output:
```
   14095  Madison & Austin
   14096  Madison & Central
   ...
```

### `nearest` — Find the closest bus stops to an address

Geocodes the address (via OpenStreetMap Nominatim — no key needed), then searches for nearby stops within a configurable radius.

```bash
# Search specific routes (fast, fewer API calls)
python cta.py nearest "333 N Michigan Ave, Chicago" --routes 20 151

# Search all routes (slow — hits the API for every route)
python cta.py nearest "333 N Michigan Ave, Chicago"

# Also show upcoming arrivals for the nearest stop
python cta.py nearest "Wrigley Field, Chicago" --routes 22 --show-arrivals
```

Options:
| Flag | Default | Description |
|------|---------|-------------|
| `--routes` | all | Limit search to specific route numbers |
| `--results` | 5 | Max number of stops to return |
| `--radius` | 2640 | Search radius in feet (2640 = ½ mile) |
| `--show-arrivals` | off | Show arrival predictions for the nearest stop |

Output:
```
Geocoded to: 41.887840, -87.624560

  1. Michigan & Wacker
     Stop #14787  |  Route 151 Northbound
     0.05 mi (265 ft) away

  2. Michigan & Lake
     Stop #14791  |  Route 151 Southbound
     0.12 mi (620 ft) away
```

### `arrivals` — Get upcoming bus arrival predictions

```bash
# By stop ID
python cta.py arrivals --stop 5029

# By stop ID, filtered to one route
python cta.py arrivals --stop 5029 --route 20

# By vehicle ID
python cta.py arrivals --vehicle 4392

# Limit number of results
python cta.py arrivals --stop 5029 --top 3
```

Output:
```
  1. Route 20 Eastbound → Michigan
       ETA: 3 min  |  Vehicle #4392  |  Stop: Madison & Pulaski

  2. Route 20 Eastbound → Michigan
       ETA: 12 min  |  Vehicle #4401  |  Stop: Madison & Pulaski
```

### `track` — Track live bus positions

```bash
# All buses on a route
python cta.py track --route 22

# Specific vehicles
python cta.py track --vehicle 4392 4401
```

Output:
```
Found 14 active bus(es):

  Bus #4392  Route 22 → Howard
       Location: 41.903, -87.631  Heading: N (5°)
       Updated: 20250207 14:32
```

### `bulletins` — View service alerts and detours

```bash
# By route
python cta.py bulletins --route 20

# By stop
python cta.py bulletins --stop 5029

# Filter by direction
python cta.py bulletins --route 20 --direction Eastbound
```

Output:
```
Found 2 bulletin(s):

  1. [HIGH] Reroute due to construction
       Affects: Route 20 Eastbound at Madison & Canal
       Eastbound Route 20 buses are temporarily rerouted via Washington...
```

## Live Bus Map (Web App)

A browser-based real-time map showing every active CTA bus, all route lines, and every stop — powered by Leaflet.js and OpenStreetMap.

![CTA Live Bus Map — city-wide overview](screenshots/overview.png)

### Quick Start

```bash
cd CTA_scripts
python server.py
```

Then open **http://localhost:8080** in your browser.

On first load the server fetches route geometry for all ~130 routes (takes 30–60 seconds). Live bus positions appear immediately while routes load in the background.

### Map Features

#### Bus Markers

Every active CTA bus appears as a colored circle labeled with its route number. Each route gets a distinct color from a 20-color high-contrast palette so you can tell routes apart at a glance.

- **Hover** over any bus to see: bus number, route name, destination, delayed status, and last update time.
- Positions **auto-refresh every 60 seconds** — markers slide to their new positions without flickering.

![Bus markers with hover tooltip](screenshots/bus-tooltip.png)

#### Route Lines (zoom ≥ 12)

Zoom into a neighborhood and route polylines appear, drawn along the actual bus paths (including turns and curves — not just stop-to-stop straight lines). Each route is drawn in its own distinct color.

- **Hover** over a route line to see the route number, full name, and direction.

![Route lines at neighborhood zoom](screenshots/route-lines.png)

#### Stop Markers (zoom ≥ 15)

Zoom in to street level and every bus stop appears as a small colored dot.

- **Hover** over a stop to see the stop name, stop number, and every route that serves it.
- **Click** a stop to open the **predictions panel** (see below).

![Stop markers with hover tooltip](screenshots/stop-tooltip.png)

#### Route Filter Panel

Click the **Routes** button (top-left, below the status bar) to open the filter sidebar. From here you can control exactly which routes appear on the map.

- **Search** — type a route number or name to filter the list (e.g. "Sedgwick" or "37").
- **Checkboxes** — toggle individual routes on/off. Each route shows a color swatch, route number, and full name.
- **Select All / Deselect All** — bulk toggle for quickly narrowing down to just the routes you care about.
- Toggling a route hides or shows its bus markers, route lines, and stop markers simultaneously.
- The bus count in the top status bar updates to reflect only the filtered routes.

![Route filter panel](screenshots/filter-panel.png)

#### Predictions Panel

Click any stop marker to open a predictions panel in the bottom-right corner showing live arrival times.

- Each prediction card shows the route, destination, direction, ETA (in minutes or "DUE"), bus number, and delayed status.
- Click the **×** button or click the map to close the panel.

![Predictions panel](screenshots/predictions.png)

#### Status Bar

The blue bar at the top of the screen shows:

- **Bus count** — total number of active buses currently visible (respects route filter).
- **Last update time** — when bus positions were last refreshed.

### Loading Sequence

1. **Immediate** — the map loads and the route filter populates.
2. **Within seconds** — live bus positions appear as colored markers.
3. **30–60 seconds** — a loading overlay shows progress as route geometry loads in the background (e.g., "Loading route 49B (75/131)…").
4. **Done** — the overlay fades away and route lines + stop markers become available when you zoom in.

### Options

```bash
python server.py --port 9000   # custom port (default 8080)
```

### API Usage

The web app uses ~131 API calls at startup (routes + patterns), then ~13 calls per minute for vehicle updates. A full day of use (~10 hours) stays comfortably under the 10,000 daily request limit. Multiple browser clients share the same server-side cache, so additional users don't increase API usage.

---

## Using as a Python Library

Each module can be imported directly:

```python
from client import load_api_key, api_get
from routes import get_routes, search_routes, get_directions, get_stops
from nearest import nearest_stops_by_address, find_nearest_stops, geocode_address
from predictions import get_predictions
from vehicles import get_vehicles_by_route
from bulletins import get_bulletins_by_route

# Automatically loads from .env or CTA_API_KEY env var
API_KEY = load_api_key()

# Find nearest stops to a location
(lat, lon), stops = nearest_stops_by_address(API_KEY, "Wrigley Field, Chicago", routes=["22"])

# Get predictions for the closest stop
preds = get_predictions(API_KEY, stop_ids=[stops[0]["stpid"]])

for p in preds:
    print(f"Route {p['rt']} arriving in {p['prdctdn']} min")
```

## Project Structure

```
CTA_scripts/
├── cta.py            # Unified CLI entry point (start here)
├── server.py         # Live map web server (python server.py)
├── index.html        # Frontend — Leaflet.js map (served by server.py)
├── client.py         # Shared API client (auth, .env loading, error handling)
├── routes.py         # Route listing, directions, stops, search
├── nearest.py        # Geocoding + nearest-stop finder
├── predictions.py    # Arrival/departure predictions
├── vehicles.py       # Real-time vehicle tracking
├── bulletins.py      # Service bulletins and alerts
├── screenshots/      # README images (map UI screenshots)
├── .env.example      # Template — copy to .env and add your key
├── .env              # Your API key (git-ignored)
├── .gitignore
└── README.md
```

## API Notes

- **Rate limit:** 10,000 requests per key per day.
- **Data freshness:** Vehicle positions update ~every 30 seconds; predictions ~every 60 seconds.
- **Parameter limits:** Most comma-separated ID parameters accept a max of 10 values.
- **Geocoding:** The `nearest` command uses OpenStreetMap's Nominatim API (free, no key required, 1 req/sec policy).

## Lessons Learned

Notes on problems encountered while building this project and how they were solved.

### CTA API Timeouts During Startup

**Problem:** The server loads route geometry for all ~130 routes at startup by calling `getpatterns` for each one. With the default 15-second urllib timeout, some requests would hang and stall the entire loading sequence — especially during peak hours when the CTA API is slower to respond.

**Solution:** Added per-request timeouts (`PATTERN_TIMEOUT = 30`), a retry mechanism with exponential backoff (2s, 4s), and graceful skipping of routes that fail after all retries. The loading thread logs warnings for retried routes and a summary of skipped ones. This means the map still works even if a few routes fail to load — it just won't show their polylines.

### Leaflet Canvas Renderer Swallows Click Events on Small Markers

**Problem:** The map uses `preferCanvas: true` for performance (rendering ~11,000 stop markers as DOM elements would be extremely slow). However, Leaflet's canvas renderer has unreliable click hit detection for small `L.circleMarker` elements (radius 5px). Hover/tooltip events worked fine, but click events on stop markers simply never fired from real mouse clicks — even though `marker.fire('click')` worked programmatically.

**What didn't work:**
- `L.DomEvent.stopPropagation(e)` on the click handler
- `bubblingMouseEvents: false` on circleMarkers
- Increasing the marker radius from 4 to 5
- Custom canvas renderer with `tolerance: 10`
- Switching to an SVG renderer (`L.svg()`)
- Custom Leaflet pane with higher z-index (`zIndex: 450`)
- Timestamp-based debounce to prevent the map click from closing the panel

**Solution:** Bypassed Leaflet's canvas hit detection entirely. Instead of attaching click handlers to individual stop markers, a single `map.on("click")` handler converts the click point to pixel coordinates and iterates through all visible stops to find the nearest one within a 14px tolerance. If a stop is close enough to where the user clicked, it opens the predictions panel. This approach is:
- **Reliable** — uses simple Euclidean distance in pixel space, no canvas hit testing involved.
- **Filter-aware** — skips stops on routes the user has hidden via the filter panel.
- **Zoom-aware** — only activates at zoom ≥ 15 (when stops are visible); at lower zooms, clicks just close any open panel.

### Route Colors: API Colors vs. Distinct Palette

**Problem:** The CTA API provides an `rtclr` (route color) field for each route, but many routes share the same color (e.g., dozens of routes are all `#336633`). On a city-wide map with 130+ routes, this makes it impossible to tell routes apart visually.

**Solution:** Ignored the API colors entirely and assigned each route a color from a hand-picked 20-color high-contrast palette. Colors are assigned in order as routes are loaded, so the same route always gets the same color within a session. The palette was chosen to maximize visual distinction even for colorblind users, with a mix of hues, saturations, and lightness values.

### API Rate Limits and Caching Strategy

**Problem:** The CTA Bus Tracker API has a 10,000 request/day limit. Naively fetching all vehicle positions every 60 seconds for ~130 routes would burn through the limit in hours. Multiple browser tabs or users would multiply the problem.

**Solution:** All API responses are cached server-side with TTLs tuned to each data type:
- **Routes:** 24 hours (route list rarely changes)
- **Patterns/stops:** 24 hours (route geometry is static)
- **Vehicles:** 55 seconds (just under the 60-second refresh interval)
- **Predictions:** Not cached (fetched on-demand per stop click)

Vehicle requests are batched 10 routes at a time (~13 API calls per refresh). The cache is shared across all browser clients via the Python server, so multiple users don't increase API usage. A full day of use (~10 hours) stays under ~8,000 calls.

### Loading UX: Show Something Immediately

**Problem:** Loading route geometry for 130 routes takes 30–60 seconds. Showing a blank map with a spinner for a full minute is a poor experience.

**Solution:** The frontend uses a phased loading sequence:
1. The map and route filter render immediately.
2. Live bus positions load within seconds (one batched API call).
3. A progress overlay shows which route is currently loading (e.g., "Loading route 49B (75/131)...").
4. Once patterns finish, route lines and stop markers become available at the appropriate zoom levels.

The user sees a functional map with moving buses almost instantly, while the heavier geometry data loads in the background.

### Zero-Dependency Backend

**Problem:** Wanted the server to be runnable with just `python server.py` — no pip install, no virtual environment, no dependencies.

**Solution:** The entire backend uses Python's standard library: `http.server.ThreadingHTTPServer` for serving, `urllib.request` for API calls, `json` for parsing, `threading` for background loading and cache locks. The tradeoff is less ergonomic code compared to using Flask or FastAPI, but the zero-friction setup is worth it for a personal tool.
