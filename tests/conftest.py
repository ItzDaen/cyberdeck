# Author: Daen
# CyberDeck test suite
#
# What these tests are for, and what they are not
# ------------------------------------------------
# This project's failure mode has never been a crash: it was a sentence
# or a cast that quietly disagreed with the system it described. So the
# tests concentrate on the places where a wrong value used to be
# accepted without complaint -- the JSON action parser, the auth cookie
# build, the volume scales -- and on the file-writing helpers, where a
# single misplaced line once duplicated a key for ever.
#
# What is not here: anything that needs a live Plasma session, a real
# audio server or the user's own appletsrc. Everything runs against
# fixtures or fakes, and nothing touches the network.

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
WEB_DIR = REPO / "src" / "web"
BIN_DIR = REPO / "src" / "bin"

# server.py and its siblings use flat imports (`from auth import ...`)
# and src/web has no __init__.py, so the package directory itself has
# to go on the path the way the runtime does.
if str(WEB_DIR) not in sys.path:
    sys.path.insert(0, str(WEB_DIR))


def _load_source_module(name: str, path: Path):
    """Import a file that is not on the import path by its location.

    `cyberhud` is an extensionless executable under src/bin, so there is
    no package for it to live in and importlib will not guess its type
    from the name. A SourceFileLoader says it outright: this is Python
    source, and here it is. The result is the same thing the interpreter
    does for `python3 src/bin/cyberhud`, minus running main().
    """
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    if spec is None:
        raise ImportError(f"cannot build a loader for {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def cyberhud():
    """The `cyberhud` script, imported as a module once."""
    return _load_source_module("cyberhud_under_test", BIN_DIR / "cyberhud")


@pytest.fixture
def hud_env(cyberhud, monkeypatch, tmp_path):
    """A fully redirected cyberhud: appletsrc, yield files and backups
    all live inside tmp_path, and are gone with it.

    Every path the module writes through is monkeypatched, so a test
    cannot touch the real desktop even by accident, and monkeypatch
    puts the real paths back when the test ends.
    """
    mod = cyberhud
    home = tmp_path / "home"
    cfg = home / ".config"
    cache = home / ".cache" / "cyberdeck"
    cfg.mkdir(parents=True)
    cache.mkdir(parents=True)

    real = cfg / "plasma-org.kde.plasma.desktop-appletsrc"
    real.write_text("", encoding="utf-8")

    for attr, path in {
        "APPLETSRC": real,
        "BACKUP_DIR": cache / "cyberdeck-deploy",
        "YIELD_FILE": cache / "yield",
        "YIELD_MANUAL": cache / "yield-manual",
        "GPU_FREE_SAVED": cache / "gpu-free-wallpapers.json",
    }.items():
        monkeypatch.setattr(mod, attr, path)

    return mod


class FakeAudio:
    """Records calls; returns what a healthy manager would return."""

    def __init__(self):
        self.calls: list[tuple[str, tuple]] = []

    async def set_source_volume(self, target, vol):
        self.calls.append(("set_source_volume", (target, vol)))
        return True

    async def set_sink_volume(self, target, vol):
        self.calls.append(("set_sink_volume", (target, vol)))
        return True

    async def set_source_mute(self, target, mute):
        self.calls.append(("set_source_mute", (target, mute)))
        return True

    async def set_sink_mute(self, target, mute):
        self.calls.append(("set_sink_mute", (target, mute)))
        return True


class FakeMedia:
    def __init__(self):
        self.calls: list[tuple[str, tuple]] = []

    async def set_player_volume(self, service, vol):
        self.calls.append(("set_player_volume", (service, vol)))
        return True

    async def seek_offset(self, service, offset):
        self.calls.append(("seek_offset", (service, offset)))
        return True

    async def set_player_position(self, service, pos, trackid=None):
        self.calls.append(("set_player_position", (service, pos, trackid)))
        return True


class FakeSystem:
    def __init__(self):
        self.calls: list[tuple[str, tuple]] = []
        self.last_error = None

    async def set_performance_mode(self, on):
        self.calls.append(("set_performance_mode", (on,)))
        return True

    def performance_mode(self):
        return {"performance_mode": "full"}

    async def suspend_system(self):
        self.calls.append(("suspend_system", ()))
        return True

    async def reboot_system(self):
        self.calls.append(("reboot_system", ()))
        return True

    async def poweroff_system(self):
        self.calls.append(("poweroff_system", ()))
        return True