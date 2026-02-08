"""Get arrival/departure predictions for CTA bus stops."""

from client import api_get


def get_predictions(
    api_key: str,
    stop_ids: list[str] | None = None,
    vehicle_ids: list[str] | None = None,
    route: str | None = None,
    top: int | None = None,
) -> list[dict]:
    """
    Get arrival predictions by stop ID(s) or vehicle ID(s).

    Exactly one of stop_ids or vehicle_ids must be provided.
    `route` can filter results when using stop_ids.
    `top` limits the number of predictions returned.
    """
    params = {}
    if stop_ids:
        params["stpid"] = ",".join(str(s) for s in stop_ids)
        if route:
            params["rt"] = route
    elif vehicle_ids:
        params["vid"] = ",".join(str(v) for v in vehicle_ids)
    else:
        raise ValueError("Provide stop_ids or vehicle_ids")

    if top:
        params["top"] = str(top)

    body = api_get("getpredictions", api_key, **params)
    return body.get("prd", [])


def format_prediction(p: dict) -> str:
    """Format a single prediction as a readable string."""
    countdown = p.get("prdctdn", "?")
    if countdown == "DUE":
        eta = "DUE NOW"
    else:
        eta = f"{countdown} min"

    delayed = " [DELAYED]" if p.get("dly", False) else ""
    return (
        f"Route {p['rt']} {p['rtdir']} → {p['des']}\n"
        f"     ETA: {eta}{delayed}  |  Vehicle #{p.get('vid', '?')}  |  Stop: {p['stpnm']}"
    )


if __name__ == "__main__":
    import argparse
    import sys
    from client import load_api_key, APIError

    parser = argparse.ArgumentParser(description="CTA bus arrival predictions")
    parser.add_argument("--key", default=None,
                        help="CTA API key (or set CTA_API_KEY env var / .env file)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--stop", nargs="+", help="Stop ID(s)")
    group.add_argument("--vehicle", nargs="+", help="Vehicle ID(s)")
    parser.add_argument("--route", help="Filter by route (only with --stop)")
    parser.add_argument("--top", type=int, help="Max number of predictions")
    args = parser.parse_args()
    api_key = load_api_key(args.key)

    try:
        preds = get_predictions(api_key, args.stop, args.vehicle, args.route, args.top)
    except APIError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    if not preds:
        print("No upcoming arrivals.")
    else:
        for i, p in enumerate(preds, 1):
            print(f"  {i}. {format_prediction(p)}")
            print()
