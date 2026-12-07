# Author: Daen
# CyberDeck test suite
#
# server.py's input handling: the coercion helpers and the config merge.

from __future__ import annotations

import pytest
import server


class TestParseBool:
    @pytest.mark.parametrize("value", [True, 1, "1", "true", "True", "yes", "on"])
    def test_truthy_values(self, value):
        assert server._parse_bool(value) is True

    @pytest.mark.parametrize("value", [False, 0, "0", "false", "no", "off", "", None, "maybe"])
    def test_falsey_values(self, value):
        assert server._parse_bool(value) is False

    def test_the_bug_that_mattered(self):
        # bool("false") is True in Python. The performance mode went
        # through a raw bool() once, so the string "false" switched the
        # GPU switch ON. These are the exact strings that used to flip.
        for value in ("false", "0", "off", "no"):
            assert server._parse_bool(value) is False


class TestParseInt:
    def test_plain_int(self):
        assert server._parse_int({"volume": 80}, "volume", 100) == 80

    def test_numeric_string(self):
        assert server._parse_int({"volume": "80"}, "volume", 100) == 80

    def test_default_when_missing(self):
        assert server._parse_int({}, "volume", 100) == 100

    def test_bad_string_raises_with_field_name(self):
        with pytest.raises(ValueError) as excinfo:
            server._parse_int({"volume": "loud"}, "volume", 100)
        message = str(excinfo.value)
        assert "volume" in message
        assert "loud" in message

    def test_null_raises_rather_than_defaulting(self):
        # JSON null is a value the client sent; it is not the same as a
        # missing key, and silently substituting the default would hide
        # a broken client.
        with pytest.raises(ValueError):
            server._parse_int({"volume": None}, "volume", 100)

    def test_list_raises(self):
        with pytest.raises(ValueError):
            server._parse_int({"volume": [1, 2]}, "volume", 100)


class TestParseFloat:
    def test_plain_float(self):
        assert server._parse_float({"offset": 12.5}, "offset", 0.0) == 12.5

    def test_numeric_string(self):
        assert server._parse_float({"position": "3.2"}, "position", 0.0) == 3.2

    def test_default_when_missing(self):
        assert server._parse_float({}, "position", 0.0) == 0.0

    def test_bad_string_raises_with_field_name(self):
        with pytest.raises(ValueError) as excinfo:
            server._parse_float({"offset": "fast"}, "offset", 0.0)
        message = str(excinfo.value)
        assert "offset" in message
        assert "fast" in message


class TestMerge:
    def test_keys_from_the_overlay_win(self):
        base = {"a": 1, "b": 2}
        over = {"b": 3, "c": 4}
        assert server._merge(base, over) == {"a": 1, "b": 3, "c": 4}

    def test_nested_dicts_merge_recursively(self):
        base = {"server": {"port": 8765, "backend_port": 8763}}
        over = {"server": {"backend_port": 9763}}
        merged = server._merge(base, over)
        assert merged["server"] == {"port": 8765, "backend_port": 9763}

    def test_lists_are_replaced_not_appended(self):
        # A dict.update over a list would replace it; the merge has to
        # do the same, because appending would double every button
        # after a config reload.
        base = {"macros": [{"id": "a"}]}
        over = {"macros": [{"id": "b"}]}
        assert server._merge(base, over)["macros"] == [{"id": "b"}]

    def test_base_is_not_mutated(self):
        base = {"a": {"x": 1}}
        server._merge(base, {"a": {"y": 2}})
        assert base == {"a": {"x": 1}}