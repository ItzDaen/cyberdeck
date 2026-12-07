# Author: Daen
# CyberDeck test suite
#
# The yield contract as the repository states it.
#
# The contract document and the UI used to tell a lie with good grammar:
# "yielding stops the audio spectrum", in six places, while the code the
# sentence described never stopped anything. The spectrum section always
# ran -- AudioSpectrum.qml has `active: true` and the panel polls the
# yield file once a second -- so the sentence was aligned to the code,
# not the other way round.
#
# These tests are the guard against the sentence coming back. They are
# deliberately narrow: they fail if a claim that was corrected is
# reintroduced anywhere in the user-facing surface, and they do not try
# to police prose quality in general.

from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Claims that were false and were corrected. None of these phrases may
# appear again in the user-facing surface.
RETIRED_CLAIMS = [
    "stops this project's audio spectrum",
    "stopping our spectrum",
    "A wallpaper swap is immediate; the spectrum is not",
    "stop the audio spectrum",
    "The audio spectrum stops",
    "spectrum takes effect after the next plasmashell restart",
]

# Facts that replaced them. At least one must survive in each surface
# that made the original claim, or the correction is gone without a
# trace.
REQUIRED_FACTS = {
    "docs/CONTRATTO-resa.md": ["The audio spectrum never stops"],
    "src/web/static/index.html": ["the audio spectrum keeps running"],
    "src/web/static/app.js": ["The audio spectrum keeps running either way"],
    "src/bin/cyberhud": ["the spectrum keeps running"],
}


def read(path: str) -> str:
    return (REPO / path).read_text(encoding="utf-8")


def test_retired_claims_are_gone():
    surfaces = [
        "docs/CONTRATTO-resa.md",
        "src/web/static/index.html",
        "src/web/static/app.js",
        "src/bin/cyberhud",
    ]
    for path in surfaces:
        text = read(path)
        for claim in RETIRED_CLAIMS:
            assert claim not in text, f"{path} reintroduces a retired claim: {claim!r}"


def test_required_facts_survive():
    for path, facts in REQUIRED_FACTS.items():
        text = read(path)
        for fact in facts:
            assert fact in text, f"{path} lost the fact: {fact!r}"