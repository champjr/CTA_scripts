#!/usr/bin/env python3
"""
CTA Live Bus Map — HTTP server.

Serves a Leaflet.js map at http://localhost:8080 showing real-time CTA bus
positions, route lines, and stop markers.  Proxies all CTA API calls so the
API key stays server-side.

Usage:
    python server.py                  # uses .env / CTA_API_KEY env var
    python server.py --port 9000      # custom port
"""

import argparse
import http.server
import json
import sys
import time
import threading
from pathlib import Path
from urllib.parse import urlparse, parse_qs

# ---------------------------------------------------------------------------
# Ensure imports work regardless of cwd
# ---------------------------------------------------------------------------
_SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPT_DIR))

from client import load_api_key, api_get, APIError  # noqa: E402
from routes import get_routes                       # noqa: E402
from vehicles import get_vehicles_by_route          # noqa: E402
from predictions import get_predictions             # noqa: E402

MAX_RETRIES = 2          # retries per route when loading patterns
PATTERN_TIMEOUT = 30     # seconds per getpatterns request

# ---------------------------------------------------------------------------
# Global state
# ---------------------------------------------------------------------------
API_KEY: str = ""
_patterns_ready = False
_patterns_progress = ""

# ---------------------------------------------------------------------------
# Simple TTL cache
# ---------------------------------------------------------------------------

class Cache:
    """Thread-safe in-memory cache with per-key TTL."""

    def __init__(self):
        self._store: dict[str, dict] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._global_lock = threading.Lock()

    def get(self, key: str, max_age: float) -> object | None:
        entry = self._store.get(key)
        if entry and (time.time() - entry["ts"]) < max_age:
            return entry["data"]
        return None

    def set(self, key: str, data: object) -> None:
        self._store[key] = {"data": data, "ts": time.time()}

    def lock_for(self, key: str) -> threading.Lock:
        with self._global_lock:
            if key not in self._locks:
                self._locks[key] = threading.Lock()
            return self._locks[key]


cache = Cache()

# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------

def _get_cached_routes() -> list[dict]:
    """Return all CTA routes (cached 24 h)."""
    cached = cache.get("routes", 86400)
    if cached is not None:
        return cached
    with cache.lock_for("routes"):
        cached = cache.get("routes", 86400)
        if cached is not None:
            return cached
        routes = get_routes(API_KEY)
        cache.set("routes", routes)
        return routes


def _get_all_vehicles() -> list[dict]:
    """Fetch vehicles for every route, batched in groups of 10."""
    cached = cache.get("vehicles", 55)
    if cached is not None:
        return cached
    with cache.lock_for("vehicles"):
        cached = cache.get("vehicles", 55)
        if cached is not None:
            return cached

        routes = _get_cached_routes()
        route_ids = [r["rt"] for r in routes]
        all_vehicles: list[dict] = []

        for i in range(0, len(route_ids), 10):
            batch = route_ids[i : i + 10]
            try:
                all_vehicles.extend(get_vehicles_by_route(API_KEY, batch))
            except (RuntimeError, APIError):
                continue  # some batches may fail or have no active vehicles

        cache.set("vehicles", all_vehicles)
        return all_vehicles


def _fetch_pattern_for_route(rt: str) -> list[dict] | None:
    """Fetch patterns for a single route with retries. Returns None on failure."""
    for attempt in range(1, MAX_RETRIES + 2):  # 1 initial + MAX_RETRIES retries
        try:
            body = api_get("getpatterns", API_KEY, timeout=PATTERN_TIMEOUT, rt=rt)
            return body.get("ptr", [])
        except APIError as e:
            if attempt <= MAX_RETRIES:
                wait = attempt * 2  # 2s, 4s backoff
                print(f"  ⚠ Route {rt}: {e} — retrying in {wait}s ({attempt}/{MAX_RETRIES})",
                      file=sys.stderr)
                time.sleep(wait)
            else:
                print(f"  ✗ Route {rt}: giving up after {MAX_RETRIES} retries — {e}",
                      file=sys.stderr)
                return None
        except RuntimeError:
            return None  # CTA-level error (e.g. no patterns for this route)
    return None


def _load_all_patterns() -> None:
    """Background thread: load route geometry + build stop index."""
    global _patterns_ready, _patterns_progress

    routes = _get_cached_routes()
    all_patterns: dict[str, list] = {}
    all_stops: dict[str, dict] = {}
    route_meta: dict[str, dict] = {}
    skipped: list[str] = []

    total = len(routes)
    for idx, r in enumerate(routes, 1):
        rt = r["rt"]
        _patterns_progress = f"Loading route {rt} ({idx}/{total})…"
        route_meta[rt] = {"rtnm": r.get("rtnm", ""), "rtclr": r.get("rtclr", "#0000FF")}

        patterns = _fetch_pattern_for_route(rt)
        if patterns is None:
            skipped.append(rt)
            continue

        route_patterns = []
        for pat in patterns:
            points = []
            stops = []
            for pt in pat.get("pt", []):
                lat = float(pt["lat"])
                lon = float(pt["lon"])
                points.append([lat, lon])
                if pt.get("typ") == "S":
                    stpid = str(pt.get("stpid", ""))
                    stpnm = pt.get("stpnm", "")
                    stops.append({"stpid": stpid, "stpnm": stpnm, "lat": lat, "lon": lon})
                    if stpid:
                        if stpid not in all_stops:
                            all_stops[stpid] = {"stpnm": stpnm, "lat": lat, "lon": lon, "routes": set()}
                        all_stops[stpid]["routes"].add(rt)

            route_patterns.append({
                "rtdir": pat.get("rtdir", ""),
                "points": points,
                "stops": stops,
            })
        all_patterns[rt] = route_patterns

        # Small delay to avoid hammering the API
        time.sleep(0.05)

    # Convert sets → sorted lists for JSON
    for info in all_stops.values():
        info["routes"] = sorted(info["routes"], key=lambda x: x.zfill(4))

    cache.set("patterns_all", all_patterns)
    cache.set("stops_all", all_stops)
    cache.set("route_meta", route_meta)
    _patterns_ready = True
    _patterns_progress = "Done"
    print(f"  ✓ Loaded patterns for {len(all_patterns)} routes, {len(all_stops)} unique stops.")
    if skipped:
        print(f"  ⚠ Skipped {len(skipped)} routes: {', '.join(skipped)}")


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

class CTAHandler(http.server.BaseHTTPRequestHandler):
    """Serves the frontend and JSON API endpoints."""

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path

        if path in ("/", "/index.html"):
            self._serve_file("index.html", "text/html")
        elif path == "/api/status":
            self._json({"ready": _patterns_ready, "progress": _patterns_progress})
        elif path == "/api/routes":
            self._json(self._handle_routes())
        elif path == "/api/patterns":
            self._json(self._handle_patterns())
        elif path == "/api/stops":
            self._json(self._handle_stops())
        elif path == "/api/vehicles":
            self._json(self._handle_vehicles())
        elif path == "/api/predictions":
            self._json(self._handle_predictions())
        else:
            self.send_error(404)

    # --- response helpers ---------------------------------------------------

    def _serve_file(self, name: str, content_type: str) -> None:
        filepath = _SCRIPT_DIR / name
        if not filepath.is_file():
            self.send_error(404, f"{name} not found")
            return
        body = filepath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: object) -> None:
        body = json.dumps(data, separators=(",", ":")).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    # --- API handlers -------------------------------------------------------

    def _handle_routes(self) -> dict:
        try:
            routes = _get_cached_routes()
        except APIError:
            return {"routes": [], "error": "Failed to fetch routes"}
        meta = cache.get("route_meta", 86400) or {}
        return {
            "routes": [
                {
                    "rt": r["rt"],
                    "rtnm": r.get("rtnm", ""),
                    "rtclr": meta.get(r["rt"], {}).get("rtclr", "#0000FF"),
                }
                for r in routes
            ]
        }

    def _handle_patterns(self) -> dict:
        if not _patterns_ready:
            return {"ready": False, "patterns": {}}
        return {"ready": True, "patterns": cache.get("patterns_all", 86400) or {}}

    def _handle_stops(self) -> dict:
        if not _patterns_ready:
            return {"ready": False, "stops": {}}
        return {"ready": True, "stops": cache.get("stops_all", 86400) or {}}

    def _handle_vehicles(self) -> dict:
        try:
            vehicles = _get_all_vehicles()
        except APIError:
            return {"vehicles": [], "error": "Failed to fetch vehicles"}
        return {
            "vehicles": [
                {
                    "vid": v["vid"],
                    "rt": v["rt"],
                    "des": v.get("des", ""),
                    "lat": v["lat"],
                    "lon": v["lon"],
                    "hdg": v.get("hdg", "0"),
                    "dly": v.get("dly", False),
                    "tmstmp": v.get("tmstmp", ""),
                }
                for v in vehicles
            ]
        }

    def _handle_predictions(self) -> dict:
        qs = parse_qs(urlparse(self.path).query)
        stop_id = qs.get("stop", [None])[0]
        if not stop_id:
            return {"error": "Missing ?stop= parameter", "predictions": []}
        try:
            preds = get_predictions(API_KEY, stop_ids=[stop_id])
            return {"predictions": preds}
        except (RuntimeError, APIError) as e:
            return {"predictions": [], "error": str(e)}

    # --- logging ------------------------------------------------------------

    def log_message(self, fmt, *args):  # noqa: ARG002
        # Suppress noisy per-request logs; keep error output
        pass


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="CTA Live Bus Map server")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default 8080)")
    args = parser.parse_args()

    global API_KEY
    API_KEY = load_api_key()

    # Start background pattern loading
    threading.Thread(target=_load_all_patterns, daemon=True).start()

    server = http.server.ThreadingHTTPServer(("", args.port), CTAHandler)
    print(f"CTA Live Map → http://localhost:{args.port}")
    print("Loading route patterns in background…")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.shutdown()


if __name__ == "__main__":
    main()
