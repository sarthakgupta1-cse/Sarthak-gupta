"""Gmail API send (gmail.send scope). Builds multipart/related HTML with inline images."""
from __future__ import annotations

import base64
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path

from ..util.http import request
from .google_auth import GoogleAuth

SEND = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


def build_message(to: str, subject: str, html: str, text: str, inline: dict[str, Path] | None = None,
                  attachments: list[Path] | None = None) -> EmailMessage:
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    html_part = msg.get_payload()[1]
    for cid, path in (inline or {}).items():
        html_part.add_related(Path(path).read_bytes(), maintype="image", subtype="jpeg", cid=f"<{cid}>",
                              filename=Path(path).name)
    for path in attachments or []:
        msg.add_attachment(Path(path).read_bytes(), maintype="application", subtype="octet-stream",
                           filename=Path(path).name)
    return msg


def send(auth: GoogleAuth, msg: EmailMessage) -> str:
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    resp = request("POST", SEND, headers=auth.headers(), json={"raw": raw}, retries=3)
    return resp.json().get("id", "")


def new_cid() -> str:
    return make_msgid(domain="rezenit.engine")[1:-1]
