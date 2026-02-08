"""Find the nearest CTA bus stop(s) to a given address."""

import json
import math
import urllib.request
import urllib.parse

from client import api_get
from routes import get_routes, get_directions, get_stops


def geocode_address(address: str) -> tuple[float, float]:
    """Geocode an address using the free Nominatim API. Returns (lat, lon)."""
    params = urllib.parse.urlencode({
        "q": address,
        "format": "json",
        "limit": 1,
        "countrycodes": "us",
    })
    url = f"https://nominatim.openstreetmap.org/search?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "CTA-Scripts/1.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        results = json.loads(resp.read().decode())
    if not results:
        raise ValueError(f"Could not geocode address: {address}")
    return float(results[0]["lat"]), float(results[0]["lon"])


def haversine_ft(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return distance in feet between two lat/lon points."""
    R = 20_902_231  # Earth radius in feet
    lat1, lon1, lat2, lon2 = (math.radians(x) for x in (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


def find_nearest_stops(
    api_key: str,
    lat: float,
    lon: float,
    max_results: int = 5,
    max_distance_ft: float = 2640,  # half mile
    routes: list[str] | None = None,
) -> list[dict]:
    """
    Find stops nearest to (lat, lon).

    If `routes` is given, only search those routes. Otherwise searches all routes
    (this makes many API calls — prefer specifying routes when possible).

    Returns a list of dicts sorted by distance:
      [{"stpid", "stpnm", "lat", "lon", "distance_ft", "route", "direction"}, ...]
    """
    route_list = routes or [r["rt"] for r in get_routes(api_key)]

    candidates = []
    seen_stop_ids = set()

    for rt in route_list:
        try:
            dirs = get_directions(api_key, rt)
        except RuntimeError:
            continue
        for d in dirs:
            try:
                stops = get_stops(api_key, rt, d)
            except RuntimeError:
                continue
            for s in stops:
                sid = s["stpid"]
                key = (sid, rt, d)
                if key in seen_stop_ids:
                    continue
                seen_stop_ids.add(key)
                dist = haversine_ft(lat, lon, float(s["lat"]), float(s["lon"]))
                if dist <= max_distance_ft:
                    candidates.append({
                        "stpid": sid,
                        "stpnm": s["stpnm"],
                        "lat": float(s["lat"]),
                        "lon": float(s["lon"]),
                        "distance_ft": round(dist),
                        "route": rt,
                        "direction": d,
                    })

    candidates.sort(key=lambda c: c["distance_ft"])
    return candidates[:max_results]


def nearest_stops_by_address(
    api_key: str,
    address: str,
    max_results: int = 5,
    max_distance_ft: float = 2640,
    routes: list[str] | None = None,
) -> tuple[tuple[float, float], list[dict]]:
    """Geocode an address, then find nearest stops. Returns ((lat,lon), stops)."""
    lat, lon = geocode_address(address)
    stops = find_nearest_stops(api_key, lat, lon, max_results, max_distance_ft, routes)
    return (lat, lon), stops


if __name__ == "__main__":
    import argparse
    import sys
    from client import load_api_key, APIError

    parser = argparse.ArgumentParser(description="Find nearest CTA bus stops to an address")
    parser.add_argument("--key", default=None,
                        help="CTA API key (or set CTA_API_KEY env var / .env file)")
    parser.add_argument("address", help="Street address to search near (e.g. '333 N Michigan Ave, Chicago')")
    parser.add_argument("--routes", nargs="*", help="Limit search to specific route numbers")
    parser.add_argument("--results", type=int, default=5, help="Max results (default 5)")
    parser.add_argument("--radius", type=float, default=2640,
                        help="Search radius in feet (default 2640 = half mile)")
    args = parser.parse_args()
    api_key = load_api_key(args.key)

    if not args.routes:
        print("Tip: Searching all routes requires many API calls.")
        print("     Use --routes 20 22 ... to narrow the search.\n")

    try:
        (lat, lon), stops = nearest_stops_by_address(
            api_key, args.address, args.results, args.radius, args.routes
        )
    except APIError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"Geocoded to: {lat:.6f}, {lon:.6f}\n")

    if not stops:
        print("No stops found within search radius.")
    else:
        for i, s in enumerate(stops, 1):
            miles = s["distance_ft"] / 5280
            print(f"  {i}. {s['stpnm']}")
            print(f"     Stop #{s['stpid']}  |  Route {s['route']} {s['direction']}")
            print(f"     {miles:.2f} mi ({s['distance_ft']} ft) away")
            print()
