#!/usr/bin/env python3
"""
CTA Bus Tracker CLI — unified entry point.

Usage:
    python cta.py <command> [options]
    python cta.py --key YOUR_API_KEY <command> [options]

API key is loaded from (in order): --key flag, CTA_API_KEY env var, .env file.

Commands:
    routes              List all CTA bus routes
    search              Search routes by name or number
    directions          Show directions for a route
    stops               List stops for a route + direction
    nearest             Find nearest bus stops to an address
    arrivals            Get upcoming arrival predictions
    track               Track live vehicle positions
    bulletins           View service bulletins / alerts
"""

import argparse
import sys

from client import load_api_key, APIError
from routes import get_routes, search_routes, get_directions, get_stops
from nearest import nearest_stops_by_address
from predictions import get_predictions, format_prediction
from vehicles import get_vehicles_by_route, get_vehicles_by_id, format_vehicle
from bulletins import get_bulletins_by_route, get_bulletins_by_stop, format_bulletin


def cmd_routes(args):
    for r in get_routes(args.key):
        print(f"  {r['rt']:>4}  {r['rtnm']}")


def cmd_search(args):
    results = search_routes(args.key, args.query)
    if not results:
        print("No matching routes.")
        return
    for r in results:
        print(f"  {r['rt']:>4}  {r['rtnm']}")


def cmd_directions(args):
    for d in get_directions(args.key, args.route):
        print(f"  {d}")


def cmd_stops(args):
    for s in get_stops(args.key, args.route, args.direction):
        print(f"  {s['stpid']:>6}  {s['stpnm']}")


def cmd_nearest(args):
    if not args.routes:
        print("Tip: Searching all routes uses many API calls.")
        print("     Use --routes 20 22 ... to narrow the search.\n")

    (lat, lon), stops = nearest_stops_by_address(
        args.key, args.address, args.results, args.radius, args.routes
    )
    print(f"Geocoded to: {lat:.6f}, {lon:.6f}\n")

    if not stops:
        print("No stops found within search radius.")
        return

    for i, s in enumerate(stops, 1):
        miles = s["distance_ft"] / 5280
        print(f"  {i}. {s['stpnm']}")
        print(f"     Stop #{s['stpid']}  |  Route {s['route']} {s['direction']}")
        print(f"     {miles:.2f} mi ({s['distance_ft']} ft) away")
        print()

    # Offer to show predictions for the nearest stop
    if stops and args.show_arrivals:
        top_stop = stops[0]
        print(f"--- Arrivals at {top_stop['stpnm']} (#{top_stop['stpid']}) ---\n")
        try:
            preds = get_predictions(args.key, stop_ids=[top_stop["stpid"]])
            if not preds:
                print("  No upcoming arrivals.")
            for j, p in enumerate(preds, 1):
                print(f"  {j}. {format_prediction(p)}")
                print()
        except RuntimeError as e:
            print(f"  {e}")


def cmd_arrivals(args):
    try:
        preds = get_predictions(args.key, args.stop, args.vehicle, args.route, args.top)
    except RuntimeError as e:
        if "No arrival times" in str(e) or "No service scheduled" in str(e):
            print("No upcoming arrivals at this stop.")
            return
        raise

    if not preds:
        print("No upcoming arrivals.")
        return
    for i, p in enumerate(preds, 1):
        print(f"  {i}. {format_prediction(p)}")
        print()


def cmd_track(args):
    if args.route:
        buses = get_vehicles_by_route(args.key, args.route)
    else:
        buses = get_vehicles_by_id(args.key, args.vehicle)

    if not buses:
        print("No active vehicles found.")
        return
    print(f"Found {len(buses)} active bus(es):\n")
    for v in buses:
        print(f"  {format_vehicle(v)}")
        print()


def cmd_bulletins(args):
    try:
        if args.route:
            bulletins = get_bulletins_by_route(args.key, args.route, args.direction)
        else:
            bulletins = get_bulletins_by_stop(args.key, args.stop)
    except RuntimeError as e:
        if "No data found" in str(e):
            print("No active bulletins.")
            return
        raise

    if not bulletins:
        print("No active bulletins.")
        return
    print(f"Found {len(bulletins)} bulletin(s):\n")
    for i, b in enumerate(bulletins, 1):
        print(f"  {i}. {format_bulletin(b)}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="CTA Bus Tracker CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--key", default=None,
                        help="CTA API key (or set CTA_API_KEY env var / .env file)")
    sub = parser.add_subparsers(dest="command", help="Available commands")

    # routes
    sub.add_parser("routes", help="List all CTA bus routes")

    # search
    p = sub.add_parser("search", help="Search routes by name or number")
    p.add_argument("query", help="Search term (route number or name)")

    # directions
    p = sub.add_parser("directions", help="Show directions for a route")
    p.add_argument("route", help="Route number (e.g. 20)")

    # stops
    p = sub.add_parser("stops", help="List stops for a route + direction")
    p.add_argument("route", help="Route number")
    p.add_argument("direction", help="Direction (e.g. 'Eastbound')")

    # nearest
    p = sub.add_parser("nearest", help="Find nearest bus stops to an address")
    p.add_argument("address", help="Street address (e.g. '333 N Michigan Ave, Chicago')")
    p.add_argument("--routes", nargs="*", help="Limit to specific route numbers")
    p.add_argument("--results", type=int, default=5, help="Max results (default 5)")
    p.add_argument("--radius", type=float, default=2640, help="Search radius in feet (default 2640)")
    p.add_argument("--show-arrivals", action="store_true",
                    help="Also show arrivals for the nearest stop")

    # arrivals
    p = sub.add_parser("arrivals", help="Get upcoming arrival predictions")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--stop", nargs="+", help="Stop ID(s)")
    g.add_argument("--vehicle", nargs="+", help="Vehicle ID(s)")
    p.add_argument("--route", help="Filter by route (only with --stop)")
    p.add_argument("--top", type=int, help="Max number of predictions")

    # track
    p = sub.add_parser("track", help="Track live bus positions")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--route", nargs="+", help="Route number(s)")
    g.add_argument("--vehicle", nargs="+", help="Vehicle ID(s)")

    # bulletins
    p = sub.add_parser("bulletins", help="View service alerts / bulletins")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--route", nargs="+", help="Route number(s)")
    g.add_argument("--stop", nargs="+", help="Stop ID(s)")
    p.add_argument("--direction", help="Direction filter (with --route)")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Resolve API key: --key flag > CTA_API_KEY env var > .env file
    args.key = load_api_key(args.key)

    dispatch = {
        "routes": cmd_routes,
        "search": cmd_search,
        "directions": cmd_directions,
        "stops": cmd_stops,
        "nearest": cmd_nearest,
        "arrivals": cmd_arrivals,
        "track": cmd_track,
        "bulletins": cmd_bulletins,
    }
    try:
        dispatch[args.command](args)
    except APIError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
