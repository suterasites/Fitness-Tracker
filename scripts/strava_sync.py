"""
Strava sync: pulls activities into data/strava/activities.json.

Usage:
    python scripts/strava_sync.py --auth       # first-time auth (gets refresh token)
    python scripts/strava_sync.py              # sync recent activities
    python scripts/strava_sync.py --full       # fetch full history (slower)
"""

import argparse
import json
import re
import sys
import time
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests

ROOT = Path(__file__).resolve().parent.parent
CREDS_FILE = ROOT / "config" / "strava_credentials.md"
DATA_DIR = ROOT / "data" / "strava"
ACTIVITIES_FILE = DATA_DIR / "activities.json"
TOKEN_CACHE = DATA_DIR / ".token_cache.json"

REDIRECT_PORT = 8421
REDIRECT_URI = f"http://localhost:{REDIRECT_PORT}/callback"
SCOPES = "read,activity:read_all"


def read_creds():
    text = CREDS_FILE.read_text(encoding="utf-8")
    def grab(key):
        m = re.search(rf"^{key}=(.*)$", text, re.MULTILINE)
        return m.group(1).strip() if m else ""
    return {
        "client_id": grab("CLIENT_ID"),
        "client_secret": grab("CLIENT_SECRET"),
        "refresh_token": grab("REFRESH_TOKEN"),
    }


def write_refresh_token(refresh_token):
    text = CREDS_FILE.read_text(encoding="utf-8")
    if re.search(r"^REFRESH_TOKEN=.*$", text, re.MULTILINE):
        text = re.sub(r"^REFRESH_TOKEN=.*$", f"REFRESH_TOKEN={refresh_token}", text, flags=re.MULTILINE)
    else:
        text += f"\nREFRESH_TOKEN={refresh_token}\n"
    CREDS_FILE.write_text(text, encoding="utf-8")


class _AuthHandler(BaseHTTPRequestHandler):
    captured_code = None
    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        if "code" in params:
            _AuthHandler.captured_code = params["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Authorised.</h1> You can close this tab.")
        else:
            self.send_response(400)
            self.end_headers()
    def log_message(self, *a, **k):
        pass


def first_time_auth():
    creds = read_creds()
    if not creds["client_id"] or not creds["client_secret"]:
        sys.exit("Fill CLIENT_ID and CLIENT_SECRET in config/strava_credentials.md first.")

    auth_url = (
        "https://www.strava.com/oauth/authorize"
        f"?client_id={creds['client_id']}"
        f"&redirect_uri={REDIRECT_URI}"
        "&response_type=code"
        f"&scope={SCOPES}"
        "&approval_prompt=force"
    )
    print(f"Opening browser for Strava authorisation...\nIf it doesn't open, visit:\n{auth_url}\n")
    webbrowser.open(auth_url)

    server = HTTPServer(("localhost", REDIRECT_PORT), _AuthHandler)
    while _AuthHandler.captured_code is None:
        server.handle_request()

    code = _AuthHandler.captured_code
    resp = requests.post("https://www.strava.com/oauth/token", data={
        "client_id": creds["client_id"],
        "client_secret": creds["client_secret"],
        "code": code,
        "grant_type": "authorization_code",
    }, timeout=30)
    resp.raise_for_status()
    token_data = resp.json()
    refresh_token = token_data["refresh_token"]
    write_refresh_token(refresh_token)
    print(f"Saved refresh token to {CREDS_FILE.name}. Auth complete.")


def get_access_token():
    creds = read_creds()
    if not creds["refresh_token"]:
        sys.exit("No refresh token. Run: python scripts/strava_sync.py --auth")
    resp = requests.post("https://www.strava.com/oauth/token", data={
        "client_id": creds["client_id"],
        "client_secret": creds["client_secret"],
        "refresh_token": creds["refresh_token"],
        "grant_type": "refresh_token",
    }, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if data.get("refresh_token") and data["refresh_token"] != creds["refresh_token"]:
        write_refresh_token(data["refresh_token"])
    return data["access_token"]


def fetch_activities(access_token, after_epoch=None, max_pages=50):
    url = "https://www.strava.com/api/v3/athlete/activities"
    headers = {"Authorization": f"Bearer {access_token}"}
    all_items = []
    page = 1
    while page <= max_pages:
        params = {"per_page": 100, "page": page}
        if after_epoch:
            params["after"] = after_epoch
        r = requests.get(url, headers=headers, params=params, timeout=30)
        if r.status_code == 429:
            print("Rate limited. Sleeping 60s...")
            time.sleep(60)
            continue
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        all_items.extend(batch)
        print(f"  page {page}: {len(batch)} activities")
        if len(batch) < 100:
            break
        page += 1
    return all_items


def load_existing():
    if ACTIVITIES_FILE.exists():
        return json.loads(ACTIVITIES_FILE.read_text(encoding="utf-8"))
    return []


def merge_activities(existing, new):
    by_id = {a["id"]: a for a in existing}
    for a in new:
        by_id[a["id"]] = a
    merged = list(by_id.values())
    merged.sort(key=lambda a: a["start_date"], reverse=True)
    return merged


def sync(full=False):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    access = get_access_token()
    existing = load_existing()

    after_epoch = None
    if not full and existing:
        most_recent = max(existing, key=lambda a: a["start_date"])
        dt = datetime.fromisoformat(most_recent["start_date"].replace("Z", "+00:00"))
        after_epoch = int(dt.timestamp()) - 86400
        print(f"Incremental sync since {dt.isoformat()}")
    else:
        print("Full history sync")

    new = fetch_activities(access, after_epoch=after_epoch)
    merged = merge_activities(existing, new)
    ACTIVITIES_FILE.write_text(json.dumps(merged, indent=2), encoding="utf-8")

    added = len({a["id"] for a in new} - {a["id"] for a in existing})
    print(f"\nFetched {len(new)} activities ({added} new). Total stored: {len(merged)}.")
    print(f"Saved to {ACTIVITIES_FILE}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--auth", action="store_true", help="First-time authorisation")
    p.add_argument("--full", action="store_true", help="Fetch full history instead of incremental")
    args = p.parse_args()
    if args.auth:
        first_time_auth()
    else:
        sync(full=args.full)


if __name__ == "__main__":
    main()
