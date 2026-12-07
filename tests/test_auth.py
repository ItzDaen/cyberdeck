# Author: Daen
# CyberDeck test suite
#
# auth.py: token creation and verification.

from __future__ import annotations

import os

import auth
import pytest


class TestVerifyToken:
    def test_matching_tokens_pass(self):
        assert auth.verify_token("abc123", "abc123") is True

    def test_mismatched_tokens_fail(self):
        assert auth.verify_token("abc123", "abc124") is False

    def test_empty_provided_fails(self):
        assert auth.verify_token("", "abc123") is False

    def test_empty_expected_fails(self):
        assert auth.verify_token("abc123", "") is False

    def test_both_empty_fails(self):
        assert auth.verify_token("", "") is False

    def test_surrounding_whitespace_ignored(self):
        # The header parse and the file read both leave the odd space;
        # comparison strips them rather than failing a valid request.
        assert auth.verify_token("  abc123  ", "abc123") is True


class TestGetOrCreateAuthToken:
    def test_creates_a_long_secret(self, tmp_path, monkeypatch):
        path = tmp_path / "auth.token"
        monkeypatch.setattr(auth, "TOKEN_PATH", path)
        token = auth.get_or_create_auth_token()
        assert len(token) >= 32
        assert path.read_text(encoding="utf-8") == token

    def test_restricts_permissions(self, tmp_path, monkeypatch):
        path = tmp_path / "auth.token"
        monkeypatch.setattr(auth, "TOKEN_PATH", path)
        auth.get_or_create_auth_token()
        mode = path.stat().st_mode & 0o777
        assert mode == 0o600, f"token file mode is {oct(mode)}, expected 0o600"

    def test_existing_valid_token_is_returned_unchanged(self, tmp_path, monkeypatch):
        path = tmp_path / "auth.token"
        path.write_text("a" * 40, encoding="utf-8")
        monkeypatch.setattr(auth, "TOKEN_PATH", path)
        assert auth.get_or_create_auth_token() == "a" * 40

    def test_existing_short_token_is_replaced(self, tmp_path, monkeypatch):
        # A file truncated by a failed write must not keep being served:
        # anything shorter than the minimum is regenerated.
        path = tmp_path / "auth.token"
        path.write_text("short", encoding="utf-8")
        monkeypatch.setattr(auth, "TOKEN_PATH", path)
        token = auth.get_or_create_auth_token()
        assert len(token) >= 32
        assert token != "short"

    def test_existing_token_with_trailing_newline_is_stripped(self, tmp_path, monkeypatch):
        path = tmp_path / "auth.token"
        path.write_text("a" * 40 + "\n", encoding="utf-8")
        monkeypatch.setattr(auth, "TOKEN_PATH", path)
        assert auth.get_or_create_auth_token() == "a" * 40