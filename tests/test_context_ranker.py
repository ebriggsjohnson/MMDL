"""Invented English contexts for the development ranker."""
import json

import pytest

from tools import context_lab
from tools.context_ranker import rank


def test_context_fixture_can_change_without_losing_saved_lookups(tmp_path, monkeypatch):
    monkeypatch.setattr(context_lab, "DEST", tmp_path)
    saved = tmp_path / "raw.json"
    saved.write_text(json.dumps({"old": "keep", "known": "cached"}))
    words = {"known", "new"}

    def capture(missing):
        assert missing == {"new"}
        return {"new": "sample"}

    monkeypatch.setattr(context_lab, "capture", capture)
    with pytest.raises(SystemExit, match="--capture"):
        context_lab.load_lookups(words)
    expected = {"known": "cached", "new": "sample"}
    assert context_lab.load_lookups(words, capture_missing=True) == expected
    assert context_lab.load_lookups(words) == expected
    assert json.loads(saved.read_text())["old"] == "keep"


def test_grammar_and_inflection():
    examples = {"glow": ["We were glowing under the lantern."],
                "glowing": ["That glowing stone rolled away."]}
    assert rank("glowing", "The glowing crystal fell.", examples) == "glowing"
    assert rank("glowing", "They are glowing under the moon.", examples) == "glow"


def test_lexical_overlap_and_abstention():
    examples = {"spark": ["Spark a debate."], "sparks": ["Catch the sparks."]}
    assert rank("sparks", "She sparks a debate.", examples) == "spark"
    for sentence in ("Sparks.", "No target.", "Sparks and sparks."):
        assert rank("sparks", sentence, examples) is None
    assert rank("sparks", "Catch the sparks.", {"a": ["the sparks"], "b": ["the sparks"]}) is None
    assert rank("sparks", "Catch the sparks.", {"a": [], "b": ["the sparks"]}) is None
