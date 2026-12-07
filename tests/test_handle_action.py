# Author: Daen
# CyberDeck test suite
#
# server.py handle_action: the dispatch table and the parsing around
# it. The route turns exceptions into a 400 carrying str(e), so a clean
# ValueError that names the field is the designed error path -- these
# tests check that the parse helpers produce exactly that, and that the
# values that do arrive reach the right manager.
#
# Async without a plugin: every coroutine is driven by asyncio.run
# inside a sync test, so the suite needs nothing beyond pytest itself.

from __future__ import annotations

import asyncio

import pytest
import server

from conftest import FakeAudio, FakeMedia, FakeSystem


def run(coro):
    return asyncio.run(coro)


def make_server() -> server.CyberDeckServer:
    s = object.__new__(server.CyberDeckServer)
    s.audio = FakeAudio()
    s.media = FakeMedia()
    s.system = FakeSystem()
    return s


class TestVolumeActions:
    def test_source_volume_reaches_audio(self):
        s = make_server()
        out = run(s.handle_action(
            {"type": "source_volume_set", "target": "mic1", "volume": 80}))
        assert out == {"success": True}
        assert s.audio.calls == [("set_source_volume", ("mic1", 80))]

    def test_source_volume_string_is_parsed(self):
        s = make_server()
        run(s.handle_action(
            {"type": "source_volume_set", "target": "mic1", "volume": "80"}))
        assert s.audio.calls == [("set_source_volume", ("mic1", 80))]

    def test_bad_volume_raises_naming_the_field(self):
        s = make_server()
        with pytest.raises(ValueError) as excinfo:
            run(s.handle_action(
                {"type": "source_volume_set", "target": "mic1",
                 "volume": "loud"}))
        assert "volume" in str(excinfo.value)
        assert s.audio.calls == []

    def test_sink_volume_reaches_audio(self):
        s = make_server()
        out = run(s.handle_action(
            {"type": "sink_volume_set", "target": "speakers", "volume": 60}))
        assert out == {"success": True}
        assert s.audio.calls == [("set_sink_volume", ("speakers", 60))]

    def test_sink_volume_bad_value_raises(self):
        s = make_server()
        with pytest.raises(ValueError):
            run(s.handle_action(
                {"type": "sink_volume_set", "target": "speakers",
                 "volume": {}}))


class TestMuteActions:
    def test_mute_string_forms(self):
        s = make_server()
        run(s.handle_action(
            {"type": "source_mute_set", "target": "mic1", "mute": "yes"}))
        assert s.audio.calls == [("set_source_mute", ("mic1", True))]

    def test_mute_false_string_is_false(self):
        s = make_server()
        run(s.handle_action(
            {"type": "source_mute_set", "target": "mic1", "mute": "false"}))
        assert s.audio.calls == [("set_source_mute", ("mic1", False))]


class TestMediaActions:
    def test_media_volume_reaches_media(self):
        s = make_server()
        out = run(s.handle_action(
            {"type": "media_volume",
             "service": "org.mpris.MediaPlayer2.spotd", "volume": 70}))
        assert out == {"success": True}
        assert s.media.calls == [("set_player_volume",
                                  ("org.mpris.MediaPlayer2.spotd", 70))]

    def test_media_seek_offset_parsed(self):
        s = make_server()
        run(s.handle_action(
            {"type": "media_seek", "service": "p", "offset": "-15"}))
        assert s.media.calls == [("seek_offset", ("p", -15.0))]

    def test_media_seek_position_parsed(self):
        s = make_server()
        run(s.handle_action(
            {"type": "media_seek", "service": "p", "position": "90.5"}))
        assert s.media.calls == [("set_player_position", ("p", 90.5, None))]

    def test_bad_seek_offset_raises_naming_the_field(self):
        s = make_server()
        with pytest.raises(ValueError) as excinfo:
            run(s.handle_action(
                {"type": "media_seek", "service": "p", "offset": "a bit"}))
        assert "offset" in str(excinfo.value)
        assert s.media.calls == []

    def test_bad_seek_position_raises_naming_the_field(self):
        s = make_server()
        with pytest.raises(ValueError) as excinfo:
            run(s.handle_action(
                {"type": "media_seek", "service": "p", "position": "later"}))
        assert "position" in str(excinfo.value)
        assert s.media.calls == []


class TestPerformanceActions:
    def test_on_false_string_is_off(self):
        # bool("false") is True. The switch used to take bool() raw, so
        # a client sending "false" turned the GPU mode ON.
        s = make_server()
        out = run(s.handle_action({"type": "performance_mode_set", "on": "false"}))
        assert s.system.calls == [("set_performance_mode", (False,))]
        assert out["success"] is True

    def test_on_true_string_is_on(self):
        s = make_server()
        run(s.handle_action({"type": "performance_mode_set", "on": "true"}))
        assert s.system.calls == [("set_performance_mode", (True,))]


class TestDispatchErrors:
    def test_unknown_action_type_raises(self):
        s = make_server()
        with pytest.raises(ValueError) as excinfo:
            run(s.handle_action({"type": "rm_rf"}))
        assert "Unknown action type" in str(excinfo.value)

    def test_unknown_system_power_action_raises(self):
        s = make_server()
        with pytest.raises(ValueError) as excinfo:
            run(s.handle_action(
                {"type": "system_power", "action": "defenestrate"}))
        assert "defenestrate" in str(excinfo.value)

    def test_known_system_power_actions_route(self):
        s = make_server()
        run(s.handle_action({"type": "system_power", "action": "suspend"}))
        assert s.system.calls == [("suspend_system", ())]