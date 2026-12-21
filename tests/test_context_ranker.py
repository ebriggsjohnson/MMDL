"""Invented English contexts for the development ranker."""
from tools.context_ranker import rank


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
