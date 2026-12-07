# Author: Daen
# CyberDeck test suite
#
# The appletsrc helpers and the performance state machine.
#
# Writing into a live Plasma config is the part of this project that
# has hurt before: set_keys used to recurse for ever when it had to
# insert a key, and create_section used to append a duplicate section on
# every call because its pattern was missing re.MULTILINE. Everything
# here runs against a file in tmp_path, so the real desktop is never
# involved -- and the tests that encode those two bugs exist exactly
# because they happened.

from __future__ import annotations

import pytest

WALLPAPER = "cyberdeck.instrument.field"

SAMPLE = f"""[Containments][26]
ItemGeometries-1920x1080=0,0,1920,1080
activityId=
formfactor=2
immutability=1
location=0
plugin=org.kde.desktopcontainment
wallpaperplugin={WALLPAPER}

[Containments][26][Wallpaper][{WALLPAPER}][General]
ShowHud=true
HudPosition=top-right
PerformanceMode=false

[Containments][3]
ItemGeometries-1920x1080=0,0,1920,1080
activityId=
formfactor=2
immutability=1
location=4
plugin=org.kde.desktopcontainment
wallpaperplugin={WALLPAPER}

[Containments][3][Wallpaper][{WALLPAPER}][General]
ShowHud=false
HudPosition=top-left
PerformanceMode=false
"""


@pytest.fixture
def configured(hud_env):
    """hud_env, with the sample desktop written into its appletsrc."""
    hud_env.APPLETSRC.write_text(SAMPLE, encoding="utf-8")
    return hud_env


class TestFindSections:
    def test_finds_both_sections(self, configured):
        lines = configured.APPLETSRC.read_text().splitlines(keepends=True)
        found = configured._find_sections(lines, configured.WALLPAPER_GROUP_RE)
        ids = [cid for _, _, cid in found]
        assert ids == ["26", "3"]

    def test_sections_do_not_overlap(self, configured):
        lines = configured.APPLETSRC.read_text().splitlines(keepends=True)
        found = configured._find_sections(lines, configured.WALLPAPER_GROUP_RE)
        # A section ends at the next bracketed header, whether or not
        # that header is one of the matched ones -- between the two
        # wallpaper sections sits a [Containments][N] header. What the
        # function must not do is let one section reach into another.
        for i, (start, end, _) in enumerate(found):
            assert start < end
            if i + 1 < len(found):
                assert end <= found[i + 1][0]


class TestSetKeys:
    def test_updates_existing_keys(self, configured):
        touched = configured.set_keys(
            configured.WALLPAPER_GROUP_RE, {"HudPosition": "bottom-left"}, None)
        assert touched == 2
        text = configured.APPLETSRC.read_text()
        assert text.count("HudPosition=bottom-left") == 2

    def test_inserts_missing_keys_once(self, configured):
        configured.set_keys(
            configured.WALLPAPER_GROUP_RE, {"HudCustomX": "123"}, None)
        text = configured.APPLETSRC.read_text()
        assert text.count("HudCustomX=123") == 2  # once per section

    def test_repeated_calls_do_not_duplicate(self, configured):
        # The infinite-recursion bug: a version that re-read the file on
        # insert never saw its own edit and inserted for ever. The same
        # key set twice must still appear exactly once per section.
        for _ in range(3):
            configured.set_keys(
                configured.WALLPAPER_GROUP_RE, {"HudCustomY": "456"}, None)
        text = configured.APPLETSRC.read_text()
        assert text.count("HudCustomY=456") == 2

    def test_only_in_limits_the_targets(self, configured):
        touched = configured.set_keys(
            configured.WALLPAPER_GROUP_RE, {"HudPosition": "center"}, {"26"})
        assert touched == 1
        text = configured.APPLETSRC.read_text()
        assert text.count("HudPosition=center") == 1
        # Containment 3 keeps its original value.
        assert "HudPosition=top-left" in text

    def test_file_still_parses_after_writes(self, configured):
        configured.set_keys(
            configured.WALLPAPER_GROUP_RE, {"HudCustomX": "1", "HudWidth": "500"}, None)
        # Every non-empty line is either a section header or a key=value.
        for line in configured.APPLETSRC.read_text().splitlines():
            if line.strip():
                assert line.startswith("[") or "=" in line, f"stray line: {line!r}"


class TestCreateSection:
    def test_creates_a_missing_section(self, configured):
        configured.create_section("99")
        text = configured.APPLETSRC.read_text()
        header = f"[Containments][99][Wallpaper][{WALLPAPER}][General]"
        assert header in text
        # With the schema's defaults.
        for key, value in configured.DEFAULTS.items():
            assert f"{key}={value}" in text

    def test_is_idempotent(self, configured):
        # The duplicate-section bug: without re.MULTILINE the search
        # never matched and every call appended another copy.
        configured.create_section("99")
        configured.create_section("99")
        configured.create_section("99")
        text = configured.APPLETSRC.read_text()
        header = f"[Containments][99][Wallpaper][{WALLPAPER}][General]"
        assert text.count(header) == 1


class TestGetKeys:
    def test_values_from_the_file(self, configured):
        keys = configured.get_keys("26")
        assert keys["HudPosition"] == "top-right"
        assert keys["ShowHud"] == "true"
        assert keys["PerformanceMode"] == "false"

    def test_missing_section_returns_defaults(self, configured):
        keys = configured.get_keys("99")
        assert keys == configured.DEFAULTS

    def test_partial_file_is_completed_with_defaults(self, configured):
        # A real config often holds only what somebody changed.
        configured.APPLETSRC.write_text(
            f"[Containments][7][Wallpaper][{WALLPAPER}][General]\n"
            "HudWidth=600\n", encoding="utf-8")
        keys = configured.get_keys("7")
        assert keys["HudWidth"] == "600"
        assert keys["HudPosition"] == configured.DEFAULTS["HudPosition"]


class TestSetPerformance:
    def test_on_writes_signal_and_state(self, configured):
        changed = configured.set_performance(True, manual=True)
        assert changed is True
        assert configured.YIELD_FILE.exists()
        assert configured.YIELD_MANUAL.exists()
        keys = configured.get_keys("26")
        assert keys["PerformanceMode"] == "true"

    def test_idempotent_second_call_changes_nothing(self, configured):
        configured.set_performance(True, manual=True)
        # Same state again: no write, no "changed".
        changed = configured.set_performance(True, manual=True, quiet=True)
        assert changed is False

    def test_off_removes_the_signal(self, configured):
        configured.set_performance(True, manual=True)
        changed = configured.set_performance(False, manual=True)
        assert changed is True
        assert not configured.YIELD_FILE.exists()
        assert configured.get_keys("26")["PerformanceMode"] == "false"

    def test_manual_choice_blocks_the_background(self, configured):
        # The rule: a person outranks a timer. A background pass must
        # not undo what was chosen by hand.
        configured.set_performance(True, manual=True)
        changed = configured.set_performance(False, manual=False, quiet=True)
        assert changed is False
        assert configured.YIELD_FILE.exists()

    def test_manual_off_keeps_the_marker(self, configured):
        # A manual OFF still records that a person chose the current
        # state. The marker is what stops a background pass from
        # overruling that choice -- including the choice to be off.
        configured.set_performance(True, manual=True)
        configured.set_performance(False, manual=True)
        assert not configured.YIELD_FILE.exists()
        assert configured.YIELD_MANUAL.exists()
        assert configured.get_keys("26")["PerformanceMode"] == "false"

    def test_auto_clears_the_marker(self, configured, capsys):
        # The only way out of a manual choice is `auto`: clear the
        # marker, go full tilt, and let the background respect it from
        # here on.
        from types import SimpleNamespace
        configured.set_performance(True, manual=True)
        configured.cmd_performance(
            SimpleNamespace(auto=False, args=["auto"], quiet=True))
        assert not configured.YIELD_MANUAL.exists()
        assert not configured.YIELD_FILE.exists()
        assert configured.get_keys("26")["PerformanceMode"] == "false"

    def test_background_respects_auto(self, configured):
        # After auto clears the marker, a background pass may act
        # again: before it, a manual choice blocked any change with
        # "a manual choice is in place"; after it, nothing stands in
        # the way, and the background can switch the state itself.
        from types import SimpleNamespace
        configured.set_performance(True, manual=True)
        configured.cmd_performance(
            SimpleNamespace(auto=False, args=["auto"], quiet=True))
        assert not configured.YIELD_MANUAL.exists()
        changed = configured.set_performance(True, manual=False, quiet=True)
        assert changed is True
        assert configured.YIELD_FILE.exists()
        assert configured.YIELD_MANUAL.exists() is False