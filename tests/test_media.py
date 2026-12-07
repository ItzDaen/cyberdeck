# Author: Daen
# CyberDeck test suite
#
# media.py: the MPRIS/PipeWire bridge. Two things here have history:
# the volume scales used to disagree with each other -- PipeWire went
# to 1.5, MPRIS was clamped to 1.0 -- and the service-name check is the
# only thing standing between a bad payload and a qdbus6 call.

from __future__ import annotations

import asyncio

import media
import pytest


def run(coro):
    return asyncio.run(coro)


class FakeProc:
    def __init__(self, returncode=0, out=b""):
        self.returncode = returncode
        self._out = out

    async def communicate(self):
        return (self._out, b"")


def fake_qdbus(calls):
    """A create_subprocess_exec replacement that records and succeeds.

    qdbus6 identity calls answer with empty output, which the function
    under test handles by falling back to the service leaf name.
    """
    async def run_exec(*args, **kwargs):
        calls.append([str(a) for a in args])
        return FakeProc()
    return run_exec


def volume_values(calls):
    """The values sent to org.mpris.MediaPlayer2.Player.Volume.

    `in` on a list tests membership, not substrings, and the qdbus6
    argument vector holds "Properties.Set", "Player" and "Volume" as
    three separate items -- so filter on the two that name the property
    and take the value as the last item.
    """
    return [c[-1] for c in calls
            if "org.freedesktop.DBus.Properties.Set" in c and "Volume" in c]


async def no_sink_inputs():
    """A PipeWire with no sink inputs at all: the loop over them does
    not run and only the MPRIS half of set_player_volume is exercised."""
    return []


class TestMatchPlayerToSink:
    def test_identity_matches(self):
        assert media._match_player_to_sink(
            "org.mpris.MediaPlayer2.spotify", "Spotify", "Spotify") is True

    def test_browser_family_matches(self):
        assert media._match_player_to_sink(
            "org.mpris.MediaPlayer2.firefox", "", "firefox-bin") is True

    def test_unrelated_names_do_not_match(self):
        assert media._match_player_to_sink(
            "org.mpris.MediaPlayer2.spotify", "Spotify", "cava") is False

    def test_empty_names_do_not_match(self):
        assert media._match_player_to_sink(
            "org.mpris.MediaPlayer2.kplayer", "", "") is False


class TestSetPlayerVolume:
    def test_invalid_service_raises(self):
        with pytest.raises(ValueError):
            run(media.MediaManager().set_player_volume("not.mpris", 50))

    def test_empty_service_raises(self):
        with pytest.raises(ValueError):
            run(media.MediaManager().set_player_volume("", 50))

    def test_mpris_gets_the_full_scale(self, monkeypatch):
        # The regression: the MPRIS half used to clamp to 1.0 while the
        # PipeWire half went to 1.5, so the two halves of the same call
        # disagreed. 150% must arrive as "1.5", not "1.0".
        calls: list[list[str]] = []
        monkeypatch.setattr(media.asyncio, "create_subprocess_exec",
                            fake_qdbus(calls))
        mm = media.MediaManager()
        monkeypatch.setattr(mm, "_get_sink_inputs", no_sink_inputs)
        out = run(mm.set_player_volume("org.mpris.MediaPlayer2.test", 150))
        assert volume_values(calls) == ["1.5"]
        assert out is True

    def test_above_150_is_clamped(self, monkeypatch):
        calls: list[list[str]] = []
        monkeypatch.setattr(media.asyncio, "create_subprocess_exec",
                            fake_qdbus(calls))
        mm = media.MediaManager()
        monkeypatch.setattr(mm, "_get_sink_inputs", no_sink_inputs)
        run(mm.set_player_volume("org.mpris.MediaPlayer2.test", 999))
        assert volume_values(calls) == ["1.5"]

    def test_negative_is_clamped_to_zero(self, monkeypatch):
        calls: list[list[str]] = []
        monkeypatch.setattr(media.asyncio, "create_subprocess_exec",
                            fake_qdbus(calls))
        mm = media.MediaManager()
        monkeypatch.setattr(mm, "_get_sink_inputs", no_sink_inputs)
        run(mm.set_player_volume("org.mpris.MediaPlayer2.test", -50))
        assert volume_values(calls) == ["0.0"]

    def test_typical_volume(self, monkeypatch):
        calls: list[list[str]] = []
        monkeypatch.setattr(media.asyncio, "create_subprocess_exec",
                            fake_qdbus(calls))
        mm = media.MediaManager()
        monkeypatch.setattr(mm, "_get_sink_inputs", no_sink_inputs)
        run(mm.set_player_volume("org.mpris.MediaPlayer2.test", 80))
        assert volume_values(calls) == ["0.8"]