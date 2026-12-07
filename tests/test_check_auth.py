# Author: Daen
# CyberDeck test suite
#
# server.py check_auth: the three ways a request can prove it owns a
# token. The cookie path gets the most attention, because it is the one
# that used to build a key with a trailing space and then look up a key
# without one -- and fail silently, which is worse than failing loudly.

from __future__ import annotations

import server


def make_server(token: str = "secret-token") -> server.CyberDeckServer:
    """A server object without running __init__."""
    s = object.__new__(server.CyberDeckServer)
    s.token = token
    return s


class TestCheckAuth:
    def test_token_in_query(self):
        s = make_server()
        assert s.check_auth({}, {"token": "secret-token"}) is True

    def test_wrong_token_in_query(self):
        s = make_server()
        assert s.check_auth({}, {"token": "wrong"}) is False

    def test_bearer_header(self):
        s = make_server()
        assert s.check_auth({"authorization": "Bearer secret-token"}, {}) is True

    def test_bearer_header_with_trailing_space(self):
        s = make_server()
        assert s.check_auth({"authorization": "Bearer secret-token "}, {}) is True

    def test_no_credentials(self):
        s = make_server()
        assert s.check_auth({}, {}) is False

    def test_empty_bearer(self):
        s = make_server()
        assert s.check_auth({"authorization": "Bearer "}, {}) is False


class TestCookieAuth:
    def test_plain_cookie(self):
        s = make_server()
        assert s.check_auth({"cookie": "auth_token=secret-token"}, {}) is True

    def test_spaces_around_the_equals(self):
        # The regression this path used to have: `auth_token = xyz`
        # produced the key "auth_token " (with the space), the lookup
        # asked for "auth_token", and the request came back 401 with no
        # hint why. Spaces around "=" are legal in a Cookie header.
        s = make_server()
        assert s.check_auth({"cookie": "auth_token = secret-token"}, {}) is True

    def test_spaces_around_both_halves(self):
        s = make_server()
        assert s.check_auth({"cookie": "  auth_token  =  secret-token  "}, {}) is True

    def test_cookie_among_other_cookies(self):
        s = make_server()
        header = "theme=dark; auth_token=secret-token; layout=compact"
        assert s.check_auth({"cookie": header}, {}) is True

    def test_wrong_cookie_value(self):
        s = make_server()
        assert s.check_auth({"cookie": "auth_token=wrong"}, {}) is False

    def test_cookie_key_without_equals_ignored(self):
        # A fragment with no "=" carries no value; it must not crash the
        # parser or match anything.
        s = make_server()
        assert s.check_auth({"cookie": "garbage; auth_token=secret-token"}, {}) is True

    def test_empty_cookie_header(self):
        s = make_server()
        assert s.check_auth({"cookie": ""}, {}) is False