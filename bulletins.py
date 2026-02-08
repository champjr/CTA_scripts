"""Fetch CTA service bulletins (alerts/detours)."""

from client import api_get


def get_bulletins_by_route(api_key: str, routes: list[str], direction: str | None = None) -> list[dict]:
    """Get service bulletins for one or more routes."""
    params = {"rt": ",".join(routes)}
    if direction:
        params["rtdir"] = direction
    body = api_get("getservicebulletins", api_key, **params)
    return body.get("sb", [])


def get_bulletins_by_stop(api_key: str, stop_ids: list[str]) -> list[dict]:
    """Get service bulletins for one or more stops."""
    body = api_get("getservicebulletins", api_key, stpid=",".join(stop_ids))
    return body.get("sb", [])


def format_bulletin(b: dict) -> str:
    """Format a bulletin as a readable string."""
    priority = b.get("prty", "")
    tag = f"[{priority.upper()}] " if priority else ""
    subject = b.get("sbj", "No subject")
    detail = b.get("dtl", b.get("brf", "No details"))

    affected = []
    for svc in b.get("srvc", []):
        parts = []
        if "rt" in svc:
            parts.append(f"Route {svc['rt']}")
        if "rtdir" in svc:
            parts.append(svc["rtdir"])
        if "stpnm" in svc:
            parts.append(f"at {svc['stpnm']}")
        if parts:
            affected.append(" ".join(parts))

    lines = [f"{tag}{subject}"]
    if affected:
        lines.append(f"     Affects: {', '.join(affected)}")
    lines.append(f"     {detail}")
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse
    import sys
    from client import load_api_key, APIError

    parser = argparse.ArgumentParser(description="CTA service bulletins")
    parser.add_argument("--key", default=None,
                        help="CTA API key (or set CTA_API_KEY env var / .env file)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--route", nargs="+", help="Route number(s)")
    group.add_argument("--stop", nargs="+", help="Stop ID(s)")
    parser.add_argument("--direction", help="Direction filter (only with --route)")
    args = parser.parse_args()
    api_key = load_api_key(args.key)

    try:
        if args.route:
            bulletins = get_bulletins_by_route(api_key, args.route, args.direction)
        else:
            bulletins = get_bulletins_by_stop(api_key, args.stop)
    except APIError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as e:
        if "No data found" in str(e):
            print("No active bulletins.")
            raise SystemExit(0)
        raise

    if not bulletins:
        print("No active bulletins.")
    else:
        print(f"Found {len(bulletins)} bulletin(s):\n")
        for i, b in enumerate(bulletins, 1):
            print(f"  {i}. {format_bulletin(b)}")
            print()
