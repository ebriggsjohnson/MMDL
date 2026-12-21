from xml.etree import ElementTree as ET

from tools.noad import audit, visible


def test_noad_visible_text_and_sense_ownership():
    root = ET.fromstring("""<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng"
    d:title="zor"><span class="hw">zor</span><span class="ph t_respell">zor</span>
    <span class="ph t_IPA">zɔr</span><span class="se1"><span class="pos">noun</span>
    <span class="ge">North</span><span class="msDict"><span class="df">a
    <b>red</b><span hidden="true">secret</span> cube</span>
    <span class="ex">first</span> | <span class="ex">second</span></span>
    <span class="msDict t_subsense"><span class="df">a block</span></span></span>
    <span class="subEntryBlock t_derivatives"><span class="gp ty_label">DERIVATIVES</span>
    <span class="subEntry"><span class="l">zoric</span></span></span></d:entry>""")
    report = audit(root)
    assert not report["issues"]
    assert "secret" not in visible(report) and "zɔr" not in visible(report)
    fields = report["fields"]
    assert [f["text"] for f in fields if f["field"] == "ipa"] == ["zɔr"]
    examples = [f for f in fields if f["field"] == "example"]
    assert [e["text"] for e in examples] == ["first", "second"]
    first, second = [f for f in fields if f["field"] == "definition"]
    assert " ".join(first["text"].split()) == "a red cube"
    assert examples[0]["scope"] == first["scope"] != second["scope"]
    assert fields[-1]["field"] == "subheadword"
    assert fields[-1]["scope"][0] != first["scope"][0]


def test_noad_unmapped_text_remains_visible_and_deferred():
    report = audit(ET.fromstring('<entry><span class="odd">unknown</span></entry>'))
    assert "entry/odd" in report["issues"]
    assert visible(report) == "unknown"


def test_variant_ipa_does_not_leak_into_visible_text():
    root = ET.fromstring('<entry><span class="vg">(alt '
                         '<span class="ph t_respell">a</span>'
                         '<span class="ph t_IPA">ɑ</span>)</span></entry>')
    report = audit(root)
    assert visible(report) == "(alt a)"
    variant, ipa = report["fields"]
    assert variant["text"] == "(alt a)" and ipa["text"] == "ɑ"
    assert variant["scope"] == ipa["scope"] != ()


def test_labeled_inflection_note_and_reference_definition():
    root = ET.fromstring("""<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng"
    d:title="zor"><span class="hw">zor</span><span class="se1">
    <span class="infg"><span class="sy">plural</span><span class="inf">zors</span></span>
    <span class="msDict"><span class="xrg" d:def="1">see <a>zorb</a></span>
    <span class="note">a note</span></span></span></d:entry>""")
    result = audit(root)
    assert not result["issues"]
    _, label, form, reference, note = result["fields"]
    assert label["field"] == "inflection_label" and form["scope"] == label["scope"]
    assert reference["field"] == "reference_definition" and reference["text"] == "see zorb"
    assert note["field"] == "note" and note["scope"] != form["scope"]
    root.find(".//*[@class='xrg']").attrib.pop(
        "{http://www.apple.com/DTDs/DictionaryService-1.0.rng}def")
    assert "missing headword or definition" in audit(root)["issues"]


def test_qualifiers_and_connectors_preserve_order_and_scope():
    root = ET.fromstring("""<entry><span class="lg">mainly <span class="ge">US</span>
        or <span class="ge">UK</span></span><span class="infg"><span class="inf">a</span>
        or <span class="inf">b</span></span><span class="unknown">mainly</span></entry>""")
    report = audit(root)
    fields = report["fields"]
    assert [f["field"] for f in fields] == [
        "qualifier", "region", "connector", "region", "inflection", "connector", "inflection"]
    assert fields[0]["scope"] == fields[3]["scope"] != fields[4]["scope"]
    assert fields[4]["scope"] == fields[5]["scope"] == fields[6]["scope"]
    assert "entry/unknown" in report["issues"]


def test_inflection_restrictions_do_not_leak_into_forms():
    root = ET.fromstring("""<entry><span class="infg">plural <span class="inf">zors</span>
        or (in sense 2) <span class="inf">zores</span></span></entry>""")
    fields = audit(root)["fields"]
    assert [(f["field"], f["text"].strip()) for f in fields] == [
        ("inflection_label", "plural"), ("inflection", "zors"),
        ("inflection_note", "or (in sense 2)"), ("inflection", "zores")]
