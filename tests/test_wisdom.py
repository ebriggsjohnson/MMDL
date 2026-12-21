from xml.etree import ElementTree as ET

from tools.alternate_keys import WISDOM, alternate_keys
from tools.ambiguity import compare_candidates
from tools.body import NS
from tools.wisdom import compare, display


def test_secondary_header_exclusion_is_scoped_and_preserves_tail():
    root = ET.fromstring("""<entry>term<span class="hgSub1 extra">origin</span> noun
        <span class="definition">meaning</span></entry>""")
    for node in root:
        node.set(NS + "priority", "2")
    notes = []
    assert " ".join(display(root, notes).split()) == "term noun meaning"
    assert notes == ["origin"]
    assert compare(root, "term origin noun meaning") == "full"
    assert compare(root, "term noun meaning") == "priority"
    assert compare(root, "term noun") == "different"
    assert compare(root, "") == "miss"


def test_optional_spellings_need_dictionary_evidence():
    root = ET.fromstring('<entry id="WDEJ_a"><span class="hwg"><span class="hw" '
                         'normalized="demo-word">demo(-)word</span></span></entry>')
    root.set(NS + "title", "demo(-)word")
    assert alternate_keys(WISDOM, root) == {"demo-word": "expanded", "demoword": "short"}
    root[0][0].set("normalized", "other")
    assert not alternate_keys(WISDOM, root)
    root.set("id", "WDJE01a")
    root.set(NS + "title", "試(験)")
    assert not alternate_keys(WISDOM, root)
    root[0][0].text = "試(験)"
    assert alternate_keys(WISDOM, root) == {"試験": "expanded", "試": "short"}
    root.set(NS + "title", "試(験)(例)")
    assert not alternate_keys(WISDOM, root)


def test_ambiguous_keys_never_silently_select_first():
    a = ET.fromstring("<entry>one</entry>")
    b = ET.fromstring("<entry>two</entry>")
    choices = [("short", a), ("short", b)]
    assert compare_candidates(choices, "two") == ("unique", b)
    assert compare_candidates(choices, "other") == ("different", None)
    assert compare_candidates(choices, None) == ("miss", None)
    assert compare_candidates(choices + [("short", b)], "two") == ("ambiguous", None)
