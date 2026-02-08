"""Track real-time CTA bus vehicle locations."""

from client import api_get


def get_vehicles_by_route(api_key: str, routes: list[str]) -> list[dict]:
    """Get vehicle positions for one or more routes (max 10)."""
    body = api_get("getvehicles", api_key, rt=",".join(routes))
    return body.get("vehicle", [])


def get_vehicles_by_id(api_key: str, vehicle_ids: list[str]) -> list[dict]:
    """Get vehicle positions for specific vehicle IDs (max 10)."""
    body = api_get("getvehicles", api_key, vid=",".join(vehicle_ids))
    return body.get("vehicle", [])


def format_vehicle(v: dict) -> str:
    """Format a vehicle record as a readable string."""
    delayed = " [DELAYED]" if v.get("dly", False) else ""
    heading = int(v.get("hdg", 0))
    compass = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][
        round(heading / 45) % 8
    ]
    return (
        f"Bus #{v['vid']}  Route {v['rt']} → {v.get('des', '?')}\n"
        f"     Location: {v['lat']}, {v['lon']}  Heading: {compass} ({heading}°)\n"
        f"     Updated: {v['tmstmp']}{delayed}"
    )


if __name__ == "__main__":
    import argparse
    import sys
    from client import load_api_key, APIError

    parser = argparse.ArgumentParser(description="Track CTA bus vehicle locations")
    parser.add_argument("--key", default=None,
                        help="CTA API key (or set CTA_API_KEY env var / .env file)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--route", nargs="+", help="Route number(s)")
    group.add_argument("--vehicle", nargs="+", help="Vehicle ID(s)")
    args = parser.parse_args()
    api_key = load_api_key(args.key)

    try:
        if args.route:
            buses = get_vehicles_by_route(api_key, args.route)
        else:
            buses = get_vehicles_by_id(api_key, args.vehicle)
    except APIError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if not buses:
        print("No active vehicles found.")
    else:
        print(f"Found {len(buses)} active bus(es):\n")
        for v in buses:
            print(f"  {format_vehicle(v)}")
            print()
