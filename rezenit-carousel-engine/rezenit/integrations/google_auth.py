"""OAuth2 access tokens from a long-lived refresh token (no client libraries needed).

Scopes requested by scripts/google_auth.py (least privilege):
  https://www.googleapis.com/auth/drive.file  – only files/folders this app created
  https://www.googleapis.com/auth/gmail.send  – send mail, cannot read the mailbox
Sheets created by the app are reachable through drive.file as well.
"""
from __future__ import annotations

import time

from ..config import env
from ..util.http import request

TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPES = ["https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/gmail.send"]


class GoogleAuthError(RuntimeError):
    pass


class GoogleAuth:
    def __init__(self, client_id: str | None = None, client_secret: str | None = None, refresh_token: str | None = None):
        self.client_id = client_id or env("GOOGLE_CLIENT_ID")
        self.client_secret = client_secret or env("GOOGLE_CLIENT_SECRET")
        self.refresh_token = refresh_token or env("GOOGLE_REFRESH_TOKEN")
        self._token: str | None = None
        self._expires = 0.0

    def configured(self) -> bool:
        return bool(self.client_id and self.client_secret and self.refresh_token)

    def token(self) -> str:
        if self._token and time.time() < self._expires - 120:
            return self._token
        if not self.configured():
            raise GoogleAuthError("Google OAuth is not configured (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REFRESH_TOKEN).")
        try:
            resp = request("POST", TOKEN_URL, data={
                "client_id": self.client_id, "client_secret": self.client_secret,
                "refresh_token": self.refresh_token, "grant_type": "refresh_token"}, retries=3)
        except Exception as exc:  # noqa: BLE001
            body = getattr(exc, "body", "")
            hint = ""
            if "invalid_grant" in body:
                hint = (" The refresh token was revoked or expired. If the OAuth consent screen is in 'Testing' mode, "
                        "tokens expire after 7 days — publish the app ('In production') and re-run scripts/google_auth.py.")
            raise GoogleAuthError(f"Could not refresh Google access token: {exc}.{hint}") from exc
        data = resp.json()
        self._token = data["access_token"]
        self._expires = time.time() + int(data.get("expires_in", 3600))
        return self._token

    def headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token()}"}
