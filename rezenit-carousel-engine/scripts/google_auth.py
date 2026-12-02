"""One-time Google authorisation → prints a refresh token for GitHub secrets.

Run on YOUR computer (it opens a browser):
    python scripts/google_auth.py --client-id XXX.apps.googleusercontent.com --client-secret YYY

Scopes (least privilege):
  drive.file  – the engine can only see/modify files and folders it created itself
  gmail.send  – send the daily report; it cannot read your mailbox
Uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import http.server
import json
import secrets
import threading
import urllib.parse
import urllib.request
import webbrowser

SCOPES = "https://www.googleapis.com/auth/drive.file https://www.googleapis.com/auth/gmail.send"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--client-id", required=True)
    ap.add_argument("--client-secret", required=True)
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    redirect = f"http://127.0.0.1:{a.port}/"
    state = secrets.token_urlsafe(16)
    result: dict = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] != state:
                self.send_response(400)
                self.end_headers()
                return
            result["code"] = q.get("code", [""])[0]
            result["error"] = q.get("error", [""])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Authorised. You can close this tab and return to the terminal.")

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", a.port), Handler)
    threading.Thread(target=server.handle_request, daemon=True).start()
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": a.client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPES,
        "access_type": "offline", "prompt": "consent", "state": state})
    print("Opening your browser. If it doesn't open, visit:\n", url)
    webbrowser.open(url)
    while "code" not in result:
        threading.Event().wait(0.5)
    server.server_close()
    if result.get("error") or not result.get("code"):
        raise SystemExit(f"Authorisation failed: {result.get('error')}")
    data = urllib.parse.urlencode({"code": result["code"], "client_id": a.client_id, "client_secret": a.client_secret,
                                   "redirect_uri": redirect, "grant_type": "authorization_code"}).encode()
    tok = json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data))
    if "refresh_token" not in tok:
        raise SystemExit("No refresh token returned. Remove the app's access at https://myaccount.google.com/permissions and retry.")
    print("\nAdd this as the GitHub secret REZENIT_GOOGLE_REFRESH_TOKEN:\n")
    print(tok["refresh_token"])
    print("\nGranted scopes:", tok.get("scope"))


if __name__ == "__main__":
    main()
