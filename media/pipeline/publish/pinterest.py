#!/usr/bin/env python3
"""Pinterest API v5: OAuth + boards + pins.

Trial cannot create production Pins. Use sandbox by default for create.
Sandbox Pins are visible only to the creator.

Usage (from media/):
  python -m pipeline.publish.pinterest auth --sandbox
  python -m pipeline.publish.pinterest boards --sandbox
  python -m pipeline.publish.pinterest create-board --name "Test" 
  python -m pipeline.publish.pinterest pin --title "..." --description "..." --link URL --image-url URL
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import secrets
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = ROOT / ".env"
TOKEN_PROD = ROOT / ".pinterest_token.json"
TOKEN_SANDBOX = ROOT / ".pinterest_token_sandbox.json"
API_PROD = "https://api.pinterest.com/v5"
API_SANDBOX = "https://api-sandbox.pinterest.com/v5"
OAUTH_AUTH = "https://www.pinterest.com/oauth/"
SCOPES = "boards:read,boards:write,pins:read,pins:write,user_accounts:read"


def load_env() -> dict[str, str]:
    data: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
    for k in (
        "PINTEREST_APP_ID",
        "PINTEREST_APP_SECRET",
        "PINTEREST_REDIRECT_URI",
        "PINTEREST_BOARD_ID",
        "PINTEREST_SANDBOX_BOARD_ID",
        "PINTEREST_SANDBOX_TOKEN",
    ):
        if os.environ.get(k):
            data[k] = os.environ[k]
    return data


def require_app(env: dict[str, str]) -> tuple[str, str, str]:
    app_id = env.get("PINTEREST_APP_ID", "").strip()
    secret = env.get("PINTEREST_APP_SECRET", "").strip()
    redirect = env.get("PINTEREST_REDIRECT_URI", "http://localhost:8765/callback").strip()
    if not app_id or not secret:
        sys.exit(f"Fill PINTEREST_APP_ID and PINTEREST_APP_SECRET in {ENV_PATH}")
    return app_id, secret, redirect


def basic_auth(app_id: str, secret: str) -> str:
    raw = f"{app_id}:{secret}".encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def token_path(sandbox: bool) -> Path:
    return TOKEN_SANDBOX if sandbox else TOKEN_PROD


def oauth_token_url(sandbox: bool) -> str:
    base = API_SANDBOX if sandbox else API_PROD
    return f"{base}/oauth/token"


def api_base(sandbox: bool) -> str:
    return API_SANDBOX if sandbox else API_PROD


def save_token(payload: dict, *, sandbox: bool) -> None:
    payload = dict(payload)
    payload["saved_at"] = int(time.time())
    payload["env"] = "sandbox" if sandbox else "production"
    path = token_path(sandbox)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Token saved: {path}")


def load_token(env: dict[str, str], *, sandbox: bool) -> dict:
    if sandbox and env.get("PINTEREST_SANDBOX_TOKEN"):
        return {
            "access_token": env["PINTEREST_SANDBOX_TOKEN"].strip(),
            "token_type": "bearer",
            "env": "sandbox",
        }
    path = token_path(sandbox)
    if not path.exists():
        hint = "auth --sandbox" if sandbox else "auth"
        sys.exit(f"No token at {path}. Run: python -m pipeline.publish.pinterest {hint}")
    return json.loads(path.read_text(encoding="utf-8"))


def refresh_if_needed(env: dict[str, str], token: dict, *, sandbox: bool) -> dict:
    refresh = token.get("refresh_token")
    if not refresh:
        return token
    saved = int(token.get("saved_at") or 0)
    expires_in = int(token.get("expires_in") or 0)
    if not saved or not expires_in or time.time() < saved + expires_in - 120:
        return token

    app_id, secret, _ = require_app(env)
    resp = requests.post(
        oauth_token_url(sandbox),
        headers={
            "Authorization": basic_auth(app_id, secret),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={"grant_type": "refresh_token", "refresh_token": refresh},
        timeout=60,
    )
    if resp.status_code >= 400:
        print(resp.text, file=sys.stderr)
        sys.exit(f"refresh failed: {resp.status_code}")
    new_payload = resp.json()
    if "refresh_token" not in new_payload and refresh:
        new_payload["refresh_token"] = refresh
    save_token(new_payload, sandbox=sandbox)
    return new_payload


def api_get(path: str, token: dict, params: dict | None = None, *, sandbox: bool = False) -> dict:
    resp = requests.get(
        f"{api_base(sandbox)}{path}",
        headers={"Authorization": f"Bearer {token['access_token']}"},
        params=params or {},
        timeout=60,
    )
    if resp.status_code >= 400:
        print(resp.text, file=sys.stderr)
        sys.exit(f"GET {path} failed: {resp.status_code}")
    return resp.json()


def api_post(path: str, token: dict, body: dict, *, sandbox: bool = False) -> dict:
    resp = requests.post(
        f"{api_base(sandbox)}{path}",
        headers={
            "Authorization": f"Bearer {token['access_token']}",
            "Content-Type": "application/json",
        },
        json=body,
        timeout=60,
    )
    if resp.status_code >= 400:
        print(resp.text, file=sys.stderr)
        sys.exit(f"POST {path} failed: {resp.status_code}")
    return resp.json()


def cmd_auth(env: dict[str, str], *, sandbox: bool) -> None:
    app_id, secret, redirect = require_app(env)
    state = secrets.token_urlsafe(16)
    qs = urllib.parse.urlencode(
        {
            "client_id": app_id,
            "redirect_uri": redirect,
            "response_type": "code",
            "scope": SCOPES,
            "state": state,
        }
    )
    url = f"{OAUTH_AUTH}?{qs}"

    parsed = urllib.parse.urlparse(redirect)
    if parsed.hostname not in {"localhost", "127.0.0.1"}:
        print("Non-localhost redirect. Open URL, then:")
        print(
            "python -m pipeline.publish.pinterest exchange --code CODE"
            + (" --sandbox" if sandbox else "")
        )
        print(url)
        return

    host = parsed.hostname or "localhost"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = parsed.path or "/"
    result: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            req = urllib.parse.urlparse(self.path)
            if req.path.rstrip("/") != path.rstrip("/"):
                self.send_response(404)
                self.end_headers()
                return
            q = urllib.parse.parse_qs(req.query)
            if q.get("state", [None])[0] != state:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"bad state")
                return
            if "error" in q:
                result["error"] = q["error"][0]
                self.send_response(400)
                self.end_headers()
                self.wfile.write(b"oauth error")
                return
            result["code"] = q.get("code", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                b"<html><body><h1>Pinterest OK</h1><p>Close this window.</p></body></html>"
            )

        def log_message(self, fmt, *args):  # noqa: A003
            return

    server = HTTPServer((host, port), Handler)
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()
    mode = "SANDBOX" if sandbox else "PRODUCTION"
    print(f"OAuth mode: {mode}")
    print("Open in browser and approve:")
    print(url)
    webbrowser.open(url)
    thread.join(timeout=300)
    server.server_close()

    if result.get("error"):
        sys.exit(f"OAuth error: {result['error']}")
    code = result.get("code")
    if not code:
        sys.exit("No code received. Check Redirect URI in Pinterest console.")
    exchange_code(env, code, sandbox=sandbox)


def exchange_code(env: dict[str, str], code: str, *, sandbox: bool) -> None:
    app_id, secret, redirect = require_app(env)
    resp = requests.post(
        oauth_token_url(sandbox),
        headers={
            "Authorization": basic_auth(app_id, secret),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect,
        },
        timeout=60,
    )
    if resp.status_code >= 400:
        print(resp.text, file=sys.stderr)
        sys.exit(f"token exchange failed: {resp.status_code}")
    payload = resp.json()
    save_token(payload, sandbox=sandbox)
    print("Scopes:", payload.get("scope"))
    next_cmd = "boards --sandbox" if sandbox else "boards"
    print(f"Done. Next: python -m pipeline.publish.pinterest {next_cmd}")


def cmd_exchange(env: dict[str, str], code: str, *, sandbox: bool) -> None:
    exchange_code(env, code, sandbox=sandbox)


def cmd_boards(env: dict[str, str], *, sandbox: bool = False) -> None:
    token = refresh_if_needed(env, load_token(env, sandbox=sandbox), sandbox=sandbox)
    data = api_get("/boards", token, {"page_size": 25}, sandbox=sandbox)
    items = data.get("items") or []
    if not items:
        print("No boards. Create one: python -m pipeline.publish.pinterest create-board --name \"...\"" + (" (sandbox default)" if sandbox else " --production"))
        return
    for b in items:
        print(f"{b.get('id')}\t{b.get('name')}\tprivacy={b.get('privacy')}")
    key = "PINTEREST_SANDBOX_BOARD_ID" if sandbox else "PINTEREST_BOARD_ID"
    print(f"\nCopy board id into media/.env -> {key}=")


def cmd_create_board(env: dict[str, str], name: str, *, sandbox: bool = True) -> None:
    token = refresh_if_needed(env, load_token(env, sandbox=sandbox), sandbox=sandbox)
    created = api_post(
        "/boards",
        token,
        {
            "name": name,
            "description": "Verni sebe sebya / Trenirovki dlya obreteniya svobody",
            "privacy": "PUBLIC",
        },
        sandbox=sandbox,
    )
    print(json.dumps(created, ensure_ascii=False, indent=2))
    print(f"\nSaved suggestion: put id into {'PINTEREST_SANDBOX_BOARD_ID' if sandbox else 'PINTEREST_BOARD_ID'}")


def cmd_pin(
    env: dict[str, str],
    *,
    title: str,
    description: str,
    link: str,
    image_url: str,
    board_id: str | None,
    sandbox: bool = True,
) -> None:
    if sandbox:
        board = (board_id or env.get("PINTEREST_SANDBOX_BOARD_ID") or "").strip()
    else:
        board = (board_id or env.get("PINTEREST_BOARD_ID") or "").strip()
    if not board:
        sys.exit("Need --board-id or board id in .env")
    token = refresh_if_needed(env, load_token(env, sandbox=sandbox), sandbox=sandbox)
    body = {
        "board_id": board,
        "title": title[:100],
        "description": description[:800],
        "link": link,
        "media_source": {
            "source_type": "image_url",
            "url": image_url,
        },
    }
    created = api_post("/pins", token, body, sandbox=sandbox)
    print(json.dumps(created, ensure_ascii=False, indent=2))
    mode = "sandbox" if sandbox else "production"
    print(f"\nMode: {mode}.")
    if sandbox:
        print("Sandbox/Trial pin is visible only to you on your profile.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Pinterest publisher for media/")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_auth = sub.add_parser("auth", help="OAuth in browser, save token")
    p_auth.add_argument("--sandbox", action="store_true", help="Exchange token for sandbox API")

    p_ex = sub.add_parser("exchange", help="Exchange code for token manually")
    p_ex.add_argument("--code", required=True)
    p_ex.add_argument("--sandbox", action="store_true")

    p_boards = sub.add_parser("boards", help="List boards")
    p_boards.add_argument("--sandbox", action="store_true")

    p_board = sub.add_parser("create-board", help="Create a board (sandbox by default)")
    p_board.add_argument("--name", required=True)
    p_board.add_argument("--production", action="store_true")

    p_pin = sub.add_parser("pin", help="Create a pin (sandbox by default)")
    p_pin.add_argument("--title", required=True)
    p_pin.add_argument("--description", required=True)
    p_pin.add_argument("--link", required=True)
    p_pin.add_argument("--image-url", required=True)
    p_pin.add_argument("--board-id")
    p_pin.add_argument("--production", action="store_true", help="Needs Standard access")

    args = parser.parse_args()
    env = load_env()

    if args.cmd == "auth":
        cmd_auth(env, sandbox=args.sandbox)
    elif args.cmd == "exchange":
        cmd_exchange(env, args.code, sandbox=args.sandbox)
    elif args.cmd == "boards":
        cmd_boards(env, sandbox=args.sandbox)
    elif args.cmd == "create-board":
        cmd_create_board(env, args.name, sandbox=not args.production)
    elif args.cmd == "pin":
        cmd_pin(
            env,
            title=args.title,
            description=args.description,
            link=args.link,
            image_url=args.image_url,
            board_id=args.board_id,
            sandbox=not args.production,
        )


if __name__ == "__main__":
    main()
