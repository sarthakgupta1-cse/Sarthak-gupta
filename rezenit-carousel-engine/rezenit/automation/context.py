"""Run context: settings, Google clients, Drive layout and the state databases."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import Settings, load_settings
from ..integrations.drive_layout import Layout, ensure_layout
from ..integrations.google_auth import GoogleAuth
from ..integrations.google_drive import FakeDrive, GoogleDrive
from ..integrations.google_sheets import FakeSheets, GoogleSheets
from ..store.db import Store
from ..store.state import StateManager
from ..util.log import get_logger

log = get_logger("context")


@dataclass
class Context:
    settings: Settings
    mode: str                         # cloud | local | fake
    auth: GoogleAuth | None = None
    drive: object | None = None
    sheets: object | None = None
    layout: Layout | None = None
    state: StateManager | None = None
    stores: dict[str, Store] = field(default_factory=dict)
    sandbox: bool = False
    sent_mail: list = field(default_factory=list)   # fake mode: captured emails

    @property
    def engine(self) -> Store:
        return self.stores["engine"]

    @property
    def research(self) -> Store:
        return self.stores["research"]

    @property
    def google(self) -> bool:
        return self.drive is not None

    def save(self, name: str = "engine") -> None:
        if self.state and name in self.stores:
            self.state.save(name)

    def close(self, save: bool = True) -> None:
        if self.state:
            for name in list(self.stores):
                self.state.close(name, save=save and name in getattr(self, "_writable", {name}))


def open_context(*, local: bool = False, fake: bool = False, sandbox: bool = False, stores=("engine", "research"),
                 writable=("engine",), settings: Settings | None = None, fake_drive=None) -> Context:
    settings = settings or load_settings()
    if fake:
        drive = fake_drive or FakeDrive()
        ctx = Context(settings, "fake", drive=drive, sheets=FakeSheets(), sandbox=sandbox)
        ctx.layout = ensure_layout(drive, settings, sandbox=sandbox)
        ctx.state = StateManager(settings)          # local files only
    elif not local and settings.google_configured():
        auth = GoogleAuth()
        drive = GoogleDrive(auth)
        ctx = Context(settings, "cloud", auth=auth, drive=drive, sheets=GoogleSheets(auth), sandbox=sandbox)
        ctx.layout = ensure_layout(drive, settings, sandbox=sandbox)
        backend = settings.state_backend()
        ctx.state = StateManager(settings, drive, ctx.layout) if backend == "drive" else StateManager(settings)
    else:
        if not local:
            log.warning("Google credentials not configured: running in LOCAL mode (no Drive/Sheets/Gmail).")
        ctx = Context(settings, "local", sandbox=sandbox)
        ctx.state = StateManager(settings)
    ctx._writable = set(writable)
    for name in stores:
        ctx.stores[name] = ctx.state.open(name, lock=name in writable)
    return ctx
