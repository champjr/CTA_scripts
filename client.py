"""Shared CTA Bus Tracker API client."""

import os
import sys
import urllib.request
import urllib.parse
import json
from pathlib import Path

BASE_URL = "https://www.ctabustracker.com/bustime/api/v2"

# Directory where this script lives (used to locate .env)
_SCRIPT_DIR = Path(__file__).resolve().parent


def load_api_key(cli_key: str | None = None) -> str:
    """
    Resolve the API key from (in priority order):
      1. Explicit value passed via --key
      2. CTA_API_KEY environment variable
      3. .env file in the project directory

    Exits with a helpful message if no key is found.
    """
    if cli_key:
        return cli_key

    # Check environment variable (covers `export CTA_API_KEY=...` and system env)
    env_val = os.environ.get("CTA_API_KEY")
    if env_val:
        return env_val

    # Try reading from .env file next to this script
    env_file = _SCRIPT_DIR / ".env"
    if env_file.is_file():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip("'\"")  # strip optional quotes
                if key == "CTA_API_KEY" and value:
                    return value

    print(
        "Error: No API key found. Provide one via:\n"
        "  1. --key flag\n"
        "  2. CTA_API_KEY environment variable\n"
        "  3. CTA_API_KEY=... in .env file\n\n"
        "Copy .env.example to .env and fill in your key:\n"
        "  cp .env.example .env",
        file=sys.stderr,
    )
    sys.exit(1)


class APIError(Exception):
    """Raised for CTA API HTTP/connection errors (non-fatal, catchable)."""
    pass


def api_get(endpoint: str, api_key: str, timeout: int = 15, **params) -> dict:
    """Make a GET request to the CTA Bus Tracker API and return parsed JSON.

    Raises:
        APIError:    on HTTP or connection failures.
        RuntimeError: on CTA-level errors (e.g. "No data found").
    """
    params["key"] = api_key
    params["format"] = "json"
    url = f"{BASE_URL}/{endpoint}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise APIError(f"HTTP error {e.code}: {e.reason}")
    except urllib.error.URLError as e:
        raise APIError(f"Connection error: {e.reason}")

    body = data.get("bustime-response", {})
    if "error" in body:
        msgs = [e.get("msg", "Unknown error") for e in body["error"]]
        raise RuntimeError("; ".join(msgs))
    return body
