"""Route and stop lookup utilities."""

from client import api_get


def get_routes(api_key: str) -> list[dict]:
    """Return all CTA bus routes."""
    body = api_get("getroutes", api_key)
    return body.get("routes", [])


def get_directions(api_key: str, route: str) -> list[str]:
    """Return valid directions for a route (e.g. 'Northbound')."""
    body = api_get("getdirections", api_key, rt=route)
    return [d["dir"] for d in body.get("directions", [])]


def get_stops(api_key: str, route: str, direction: str) -> list[dict]:
    """Return all stops for a route + direction."""
    body = api_get("getstops", api_key, rt=route, dir=direction)
    return body.get("stops", [])


def search_routes(api_key: str, query: str) -> list[dict]:
    """Search routes by number or name substring (case-insensitive)."""
    query = query.lower()
    return [
        r for r in get_routes(api_key)
        if query in r["rt"].lower() or query in r["rtnm"].lower()
    ]


def list_all_stops_for_route(api_key: str, route: str) -> dict[str, list[dict]]:
    """Return {direction: [stops]} for every direction on a route."""
    result = {}
    for d in get_directions(api_key, route):
        result[d] = get_stops(api_key, route, d)
    return result


if __name__ == "__main__":
    import argparse
    import sys
    from client import load_api_key, APIError

    parser = argparse.ArgumentParser(description="CTA route & stop lookup")
    parser.add_argument("--key", default=None,
                        help="CTA API key (or set CTA_API_KEY env var / .env file)")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("routes", help="List all routes")

    p_search = sub.add_parser("search", help="Search routes by name/number")
    p_search.add_argument("query")

    p_dirs = sub.add_parser("directions", help="Get directions for a route")
    p_dirs.add_argument("route")

    p_stops = sub.add_parser("stops", help="Get stops for route + direction")
    p_stops.add_argument("route")
    p_stops.add_argument("direction")

    args = parser.parse_args()
    api_key = load_api_key(args.key)

    try:
        if args.cmd == "routes":
            for r in get_routes(api_key):
                print(f"  {r['rt']:>4}  {r['rtnm']}")
        elif args.cmd == "search":
            results = search_routes(api_key, args.query)
            if not results:
                print("No matching routes.")
            for r in results:
                print(f"  {r['rt']:>4}  {r['rtnm']}")
        elif args.cmd == "directions":
            for d in get_directions(api_key, args.route):
                print(f"  {d}")
        elif args.cmd == "stops":
            for s in get_stops(api_key, args.route, args.direction):
                print(f"  {s['stpid']:>6}  {s['stpnm']}")
        else:
            parser.print_help()
    except APIError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
