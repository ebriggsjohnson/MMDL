"""Synthetic checks for the opt-in field selector."""
from xml.etree import ElementTree as ET
import pytest

from dictionary_sources import SOURCES
from profiles import connection_profiles, default_profile_id_for_dict
from structured import extract, render
from structured_lookup import lookup


def article(text, bundle=""):
    root = ET.fromstring("<entry>" + text + "</entry>")
    result = extract(root, bundle)
    assert "".join(v for _, v in result.ledger) == "".join(root.itertext())
    return result


def test_pairing_and_reading_keep_their_own_fields():
    a = article('''<span class="hwg"><span class="hw">sample</span>
    <span class="pr"><span class="ph">sound</span></span></span>
    <span class="gramb"><span class="ps">verb</span><span class="semb">
    <span class="trg"><span class="trans">meaning</span><span class="trans ty_pinyin">tone</span></span>
    <span class="exg"><span class="ex">unpaired</span></span>
    <span class="exg"><span class="ex">source</span>
    <span class="trg"><span class="trans">target</span></span></span></span></span>''')
    assert a.values("definitions") == ["meaning"]
    assert a.values("reading") == ["tone"]
    assert a.values("pronunciation") == ["sound"]
    assert a.values("pos") == ["verb"]
    examples = [v for v in a.fragments if v.part.startswith("example")]
    assert examples[0].example != examples[1].example == examples[2].example
    html = render(a, {"examples", "example_translation"})
    assert html.count("<br>") == 1 and " — " in html and "meaning" not in html
    assert not render(a, {"synonyms"})


def test_partial_unknown_hidden_and_subentries():
    a = article('''<span class="sg"><span class="se1"><span class="msDict">
    <span class="df">one &amp; <span hidden="true">secret</span>&lt;two&gt;</span>
    <span class="new">unmapped</span></span></span></span>
    <span class="subEntryBlock"><span class="df">compound</span></span>''')
    assert a.values("definitions") == ["one & <two>"]
    assert a.values("other") == ["unmapped"] and a.values("phrases") == ["compound"]
    assert render(a, {"definitions"}) == '<span class="mmdl-definitions">one &amp; &lt;two&gt;</span>'
    assert "secret" not in a.visible()


def test_image_deferral_and_hidden_image():
    assert not render(article('<span class="df">a<img/>b</span>'), {"definitions"})
    assert render(article('<span class="df">a<img hidden="true"/>b</span>'), {"definitions"})


def test_ipa_and_alternate_forms_do_not_leak_into_primary_reading():
    a = article('''<span class="hg"><span class="ph t_respell">read</span>
    <span class="ph t_IPA">ipa</span><span class="infg"><span class="ph">secondary</span>
    </span></span>''', "com.apple.dictionary.NOAD")
    assert a.values("pronunciation") == ["read"] and a.values("ipa") == ["ipa"]
    assert "ipa" not in a.visible()


def test_never_choose_a_direction_by_default():
    name = next(name for name, (_, _, sides) in SOURCES.items() if "es-en" in sides)
    assert lookup(None, name, "sample", {"definitions"}, "") == ("", "direction")
    assert lookup(None, name, "sample", {"definitions"}, "de-fr") == ("", "direction")
    assert "structured" not in connection_profiles("invented source")
    for name in SOURCES:
        assert default_profile_id_for_dict(name) != "structured"
        parts = connection_profiles(name)["structured"]["fields"]
        assert {"definitions", "synonyms"} & parts.keys()


def test_explicit_edge_separators_do_not_leak_into_fields():
    a = article('''<span class="syn">one<span class="gp">, </span></span>
    <span class="syn">two<span class="gp">, </span>three</span>
    <span class="df">literal;</span><span class="ex"><span class="lbl"> | </span>example</span>
    <span class="sn">▸ </span>''')
    assert a.values("synonyms") == ["one", "two, three"]
    assert a.values("definitions") == ["literal;"]
    assert a.values("examples") == ["example"]
    assert not a.values("other")
    assert "one, " in a.visible()


def test_header_variants_and_duplicate_pronunciation():
    a = article('<b class="hg"><i class="hw">word<i class="gp ty_hom">2</i></i>'
                '<i class="pr"><i class="ph ty_jyutping">tone3</i>'
                '<i class="ph ty_jyutping_sup">tone³</i>'
                '<i class="ph ty_jyutping_sup">tone⁵</i></i>'
                '<i class="fg"><b class="f">variant</b></i></b>',
                "com.apple.dictionary.ja.Daijirin")
    assert a.values("headword") == ["word"]
    assert a.values("pronunciation") == ["tone3", "tone⁵"]
    assert a.values("variants") == ["variant"]
    assert a.visible() == "word2tone3tone³tone⁵variant"


def test_usage_patterns_and_inline_labels_retain_context():
    a = article('<b class="frmg"><i class="frm">forms</i></b>'
                '<b class="trgg"><b class="frmg"><i class="frm">a form</i></b></b>'
                '<i class="cnt">countable</i><i class="co">paper</i>'
                '<i class="trans">noun<i class="tgr"> (f.)</i></i><i class="tgr">plural</i>')
    assert a.values("inflections") == ["forms"]
    assert a.values("labels") == ["a form", "countable", "paper", "plural"]
    assert a.values("definitions") == ["noun (f.)"]


def test_readings_are_bound_to_their_own_translation_and_example():
    a = article("""<b class="semb">
    <b class="trg"><i class="trans">first</i><i class="trans ty_pinyin">one</i>
    <i class="trans ty_pinyin">alternate</i><i class="trans">second</i>
    <i class="trans ty_pinyin">two</i></b>
    <b class="exg"><i class="ex">source</i><b class="trg"><i class="trans">target</i>
    <i class="trans ty_pinyin">three</i></b></b></b>""")
    assert a.values("reading") == ["one", "alternate", "two", "three"]
    assert a.values("definition_reading") == ["one", "alternate", "two"]
    assert a.values("example_reading") == ["three"]
    lines = render(a, {"definitions", "definition_reading"}).split("<br>")
    assert len(lines) == 2 and "alternate" in lines[0] and "two" in lines[1]
    assert "three" not in "".join(lines)
    assert render(a, {"reading"}) == render(a, {"definition_reading", "example_reading"})
    assert "<br>" not in render(a, {"examples", "example_translation", "example_reading"})
    assert "<br>" in render(a, {"examples", "example_reading"})


def test_reading_does_not_attach_to_neighbor_or_hidden_target():
    a = article("""<b class="trg"><i class="trans">visible</i></b>
    <b class="trg"><i class="trans" hidden="true">hidden</i>
    <i class="trans ty_pinyin">unattached</i></b>""")
    assert "<br>" in render(a, {"definitions", "reading"})


def test_crown_english_and_reading_notes_keep_independent_fields():
    a = article("""<b class="trg"><i class="trans">字</i>
        <i class="trans ty_pinyin">zì <i class="gl">usage</i></i></b>
        <b class="trg"><i class="oup_label">English</i><i class="trans">character</i></b>""",
        "com.apple.dictionary.zhs-ja.Crown")
    assert a.values("definitions") == ["字"]
    assert a.values("definition_reading") == ["zì"]
    assert a.values("labels") == ["usage"]
    assert a.values("english_gloss") == ["character"]
    assert "character" not in render(a, {"definitions", "reading"})
