"""Logging that never prints secrets."""
from __future__ import annotations

import logging
import os
import sys

_SECRET_ENV = ("OPENROUTER_API_KEY", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN", "BRAVE_SEARCH_API_KEY",
               "YOUTUBE_API_KEY", "SUPABASE_SERVICE_ROLE_KEY", "CLOUDFLARE_API_TOKEN", "X_BEARER_TOKEN",
               "THREADS_ACCESS_TOKEN", "REDDIT_CLIENT_SECRET", "REPORT_RECIPIENT")


class _Redact(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for name in _SECRET_ENV:
            val = os.environ.get(name)
            if val and len(val) > 6 and val in msg:
                msg = msg.replace(val, f"<{name}>")
        record.msg, record.args = msg, ()
        return True


_configured = False


def get_logger(name: str) -> logging.Logger:
    global _configured
    if not _configured:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%H:%M:%S"))
        handler.addFilter(_Redact())
        root = logging.getLogger("rezenit")
        root.addHandler(handler)
        root.setLevel(os.environ.get("REZENIT_LOG_LEVEL", "INFO"))
        _configured = True
    return logging.getLogger(f"rezenit.{name}")
