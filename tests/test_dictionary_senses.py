"""Synthetic local sense links."""
from xml.etree import ElementTree as ET

import pytest

from dictionary_senses import linked_sense
from structured import extract


IDENT = "t_id00000000-1111-2222-3333-444444444444"
FRAGMENT = f"xpointer(//*[@id='{IDENT}'])"
BUNDLE = "com.apple.dictionary.te-en.oup"


def fixture():
    return ET.fromstring(f"""<entry id="t_record"><span class="sg">
        <span class="encl"><span class="trans">unrelated</span></span>
        <span class="encl" id="{IDENT}"><span class="trans">wanted</span></span>
    </span></entry>""")


@pytest.mark.parametrize("lang", ["te", "ta", "ur"])
def test_only_requested_sense(lang):
    root = fixture()
    root.set("id", lang[0] + "_record")
    root[0][1].set("id", lang[0] + IDENT[1:])
    bundle = f"com.apple.dictionary.{lang}-en.oup"
    target = linked_sense(root, FRAGMENT.replace("t_id", lang[0] + "_id"), bundle, lang + "-en")
    assert target is root[0][1]
    assert extract(target, bundle).values("definitions") == ["wanted"]


@pytest.mark.parametrize("fragment", ["", IDENT, "#" + FRAGMENT, FRAGMENT + "/..",
                                      FRAGMENT.replace("t_id", "u_id"),
                                      FRAGMENT.replace("1111", "aaaa")])
def test_unsupported_or_missing_target(fragment):
    assert linked_sense(fixture(), fragment, BUNDLE, "te-en") is None


def test_reject_other_routes_and_ambiguous_ids():
    root = fixture()
    assert linked_sense(root, FRAGMENT, "com.apple.dictionary.th-en.oup", "th-en") is None
    assert linked_sense(root, FRAGMENT, BUNDLE, "en-te") is None
    root.set("id", "e_reverse")
    assert linked_sense(root, FRAGMENT, BUNDLE, "te-en") is None
    root = fixture()
    root[0][0].set("id", IDENT)
    assert linked_sense(root, FRAGMENT, BUNDLE, "te-en") is None
    root = fixture()
    root[0][1].set("class", "csec")
    assert linked_sense(root, FRAGMENT, BUNDLE, "te-en") is None


@pytest.mark.parametrize("level", [0, 1, 2])
def test_hidden_target_or_ancestor(level):
    root = fixture()
    [root, root[0], root[0][1]][level].set("hidden", "true")
    assert linked_sense(root, FRAGMENT, BUNDLE, "te-en") is None
