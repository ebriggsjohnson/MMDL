from xml.etree import ElementTree as ET

import pytest

from tools.sdcc import candidate, extract

XML = """<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" d:title="甲">
<span class="hw">甲</span><span class="ph">jiǎ</span>
<span class="se2"><span class="pos">名<d:pos/></span>
<span class="df">第一句。<span hidden="true">秘密</span>第二句。</span>
<span class="ex">这是<span class="rf">甲</span>。</span></span>
<span class="note"><span class="lbl">用法说明 </span>提示。</span></d:entry>"""
RAW = "甲 jiǎ 名 第一句。第二句。这是甲。 用法说明 提示。"


def test_fields_retain_tails_and_hide_only_explicit_subtrees():
    root = ET.fromstring(XML)
    ledger, issues, entry = extract(root)
    assert not issues
    assert ("hidden", "秘密") in ledger
    assert entry.senses[0].definition == "第一句。第二句"
    assert entry.senses[0].examples == ["这是甲"]
    assert entry.sections == {"usage_notes": "提示。"}
    assert candidate(root, RAW) == (entry, [])
    assert candidate(root, RAW + "其他")[0] is None


@pytest.mark.parametrize("change", [
    ("用法说明", "其他"),
    ("<d:pos/>", "<img/>"),
    ('class="ex"', 'class="unknown"'),
    ("</d:entry>", '<span class="ph">jià</span></d:entry>'),
])
def test_unresolved_layouts_do_not_emit_partial_candidates(change):
    root = ET.fromstring(XML.replace(*change))
    assert extract(root)[1]
    assert candidate(root, RAW)[0] is None


def test_entry_labels_and_cross_reference_keep_their_scope():
    xml = XML.replace('<span class="hw">', '<span class="hg"><span class="hw">').replace(
        '<span class="se2">', '<span class="vg">（乙）</span><span class="lg">'
        '<span class="reg">〈口〉</span></span></span><span class="sg">'
        '<span class="se1"><span class="se2">').replace(
        '<span class="note">', '<span class="msDict"><span class="xrg">见“'
        '<a>丙</a>”。</span></span></span></span><span class="note">')
    _, issues, entry = extract(ET.fromstring(xml))
    assert not issues
    assert entry.sections == dict(variants="（乙）", register="〈口〉",
                                  cross_reference="见“丙”。", usage_notes="提示。")
    assert entry.senses[0].pos == "名"


def test_independent_scores_count_fallback_and_exclude_unreviewed():
    from dataclasses import asdict
    from tools.score_sdcc import score
    row = dict(word="甲", raw=RAW, xml=XML, reviewed=asdict(extract(ET.fromstring(XML))[2]))
    data = dict(meta=dict(bundle="com.apple.dictionary.zh_CN.SDCC"),
                entries=[row, dict(row, raw=None), dict(word="乙")])
    result = score(data)
    assert result["unreviewed"] == 1
    assert result["totals"]["xml"]["exact_rate"] == 0.5
    assert result["totals"]["xml"]["coverage"] == 0.5
    assert result["totals"]["xml"]["deferred"] == 1


def test_duplicate_selection_requires_unique_visible_match():
    from tools.sdcc import select_candidate
    roots = [ET.fromstring(XML.replace('<span class="hw">甲</span>',
             f'<span class="hg"><span class="hw" homograph="{n}">甲'
             f'<span class="gp ty_hom">{n}</span></span></span>')) for n in (1, 2)]
    raw = RAW.replace("甲 ", "甲 2 ")
    entry, status = select_candidate(roots, raw)
    assert status == "candidate"
    assert entry.sections["homograph"] == "2"
    assert entry.senses[0].number == ""
    assert select_candidate(roots * 2, raw) == (None, "ambiguous")
    assert select_candidate(roots, RAW) == (None, "unaligned")
    assert select_candidate(roots, None) == (None, "miss")
    roots[1].find(".//*[@homograph]").set("homograph", "3")
    assert select_candidate(roots, raw) == (None, "unsupported")


def test_reference_only_sense_and_ordered_variants():
    start = XML.split('<span class="se2">')[0].replace('<span class="hw">',
        '<span class="hg"><span class="hw">')
    root = ET.fromstring(start + '''
    <span class="vg">（乙）</span><span class="vg">（丙）</span></span>
    <span class="sg"><span class="se1">
    <span class="se2"><span class="msDict"><span class="xrg">见“<a>丁</a>”。</span>
    </span></span><span class="se2"><span class="df">另一义。</span></span>
    <span class="note"><span class="lbl">用法说明</span>提示。</span>
    <span class="msDict"><span class="xrg">另见其他。</span></span>
    </span></span></d:entry>''')
    _, issues, entry = extract(root)
    assert not issues
    assert entry.sections["variants"] == "（乙）（丙）"
    assert entry.sections["cross_reference"] == "另见其他。"
    assert entry.senses[0].cross_reference == "见“丁”。"
    assert entry.senses[0].definition == ""
    assert entry.senses[1].definition == "另一义"


BLOCK = """<span class="subEntryBlock"><span class="subEntry">
<span class="x_xoh"><span class="l">甲乙</span><span class="pr">
<span class="ph">jiǎyǐ</span></span><span class="posg"><span class="pos">名</span></span></span>
<span class="se2"><span class="msDict"><span class="df">组合。</span></span></span>
<span class="msDict"><span class="xrg">另见<a type="seealso" title="甲">jià</a>。</span></span>
</span></span>"""
HEADER = XML.split('<span class="se2">')[0]


def test_compound_keeps_own_reading_and_parent_link():
    root = ET.fromstring(HEADER + BLOCK + "</d:entry>")
    _, issues, entry = extract(root)
    assert not issues
    assert entry.pronunciation == "jiǎ" and not entry.senses
    assert entry.sections == {"cross_reference": "另见jià。"}
    child, = entry.subentries
    assert (child.headword, child.pronunciation, child.pos) == ("甲乙", "jiǎyǐ", "名")
    assert not child.sections and child.senses[0].definition == "组合"
    root.find(".//a").set("title", "甲乙")
    _, issues, entry = extract(root)
    assert not issues and not entry.sections
    assert entry.subentries[0].sections["cross_reference"] == "另见jià。"


def test_nested_compound_stays_with_its_numbered_sense():
    block = BLOCK.replace('<span class="se2">', '').replace('组合。</span></span></span>',
                                                          '组合。</span></span>')
    root = ET.fromstring(HEADER + '<span class="sg"><span class="se1">'
                         '<span class="se2"><span class="sn">①</span>'
                         '<span class="df">简单。</span></span>'
                         '<span class="se2"><span class="sn">②</span>' + block +
                         '</span></span></span></d:entry>')
    _, issues, entry = extract(root)
    assert not issues
    first, second = entry.senses
    assert first.definition == "简单"
    assert second.number == "②" and not second.definition
    assert second.subentries[0].senses[0].definition == "组合"


def test_hidden_compounds_and_unknown_child_content():
    xml = XML.replace("</d:entry>", BLOCK + "</d:entry>")
    hidden = xml.replace('class="subEntryBlock"', 'class="subEntryBlock" hidden="true"')
    assert extract(ET.fromstring(hidden))[2] == extract(ET.fromstring(XML))[2]
    unknown = xml.replace('class="df">组合', 'class="unmapped">组合')
    assert extract(ET.fromstring(unknown))[1]


def test_origin_and_alternate_form_have_distinct_scopes():
    xml = HEADER + """<span class="etym">来源甲。</span><span class="sg"><span class="se1">
    <span class="se2"><span class="msDict"><span class="etym">来源乙。</span>
    <span class="df">定义。</span><span class="vg">也说丙。</span></span></span>
    <span class="se2"><span class="msDict"><span class="xrg">见丁。</span>
    <span class="df">另一义。</span></span></span><span class="vg">也说戊。</span>
    </span></span></d:entry>"""
    _, issues, entry = extract(ET.fromstring(xml))
    assert not issues
    assert entry.sections == {"origin": "来源甲。", "alternate_form": "也说戊。"}
    first, second = entry.senses
    assert first.definition == "定义"
    assert (first.origin, first.alternate_form) == ("来源乙。", "也说丙。")
    assert second.reference_first and second.cross_reference == "见丁。"


def test_glyph_inside_note_requires_review_even_when_text_matches():
    xml = XML.replace('提示。', '提<img class="gi stroke"/>示。')
    entry, issues = candidate(ET.fromstring(xml), RAW)
    assert entry is None and "image" in issues
    hidden = xml.replace('<img ', '<img hidden="true" ')
    assert not candidate(ET.fromstring(hidden), RAW)[1]


def test_lettered_subsenses_keep_examples_under_parent():
    root = ET.fromstring(HEADER + """<span class="se2"><span class="sn">①</span>
        <span class="pos">量</span>
        <span class="msDict t_subsense"><span class="sn">a.</span>
        <span class="df">第一义。</span><span class="ex">例甲。</span></span>
        <span class="msDict t_subsense"><span class="sn">b.</span>
        <span class="df">第二义。</span><span class="ex">例乙。</span></span>
        </span></d:entry>""")
    _, issues, entry = extract(root)
    assert not issues
    parent, = entry.senses
    assert parent.number == "①" and parent.pos == "量" and not parent.examples
    assert [(s.number, s.definition, s.examples) for s in parent.subsenses] == [
        ("a.", "第一义", ["例甲"]), ("b.", "第二义", ["例乙"])]


def test_see_below_and_missing_latin_reading():
    xml = HEADER.replace("甲", "ABC").replace('<span class="ph">jiǎ</span>', '') + """
        <span class="se2"><span class="msDict">见下<span class="gp">。</span><span class="df t_SeeBelow"><span class="xrg">甲乙。</span></span></span></span>
        <span class="note t_Oxford_copyright">© synthetic</span></d:entry>"""
    _, issues, entry = extract(ET.fromstring(xml))
    assert not issues
    assert entry.senses[0].cross_reference == "见下。甲乙。"
    assert not entry.senses[0].definition and not entry.pronunciation
    assert entry.sections == {"copyright": "© synthetic"}
    assert "missing pronunciation" in extract(ET.fromstring(xml.replace("ABC", "甲")))[1]


def test_notes_and_sibling_forms_keep_their_scope():
    root = ET.fromstring('''<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" d:title="甲乙">
    <span class="hw">甲·乙</span><span class="ph">sample</span><span class="sg"><span class="se1">
    <span class="se2"><span class="msDict"><span class="df">A。</span><span class="df">B。</span>
    <span class="note"><span class="lbl">用法说明</span>C</span></span></span>
    <span class="vg">D</span><span class="se2"><span class="df">E。</span></span>
    <span class="msDict"><span class="xrg">F</span>
    <span class="note"><span class="lbl">用法说明</span>G</span>
    <span class="note"><span class="lbl">用法说明</span>H</span>
    <span class="xrg">I</span></span></span></span></d:entry>''')
    _, issues, entry = extract(root)
    assert not issues
    assert entry.senses[0].definition == "A。B"
    assert entry.senses[0].usage_notes == "C"
    assert entry.sections == {"printed_headword": "甲·乙", "alternate_after_1": "D",
                              "cross_reference": "F", "usage_notes": "G\nH",
                              "additional_reference": "I"}


def test_compound_can_be_a_reference_without_a_reading():
    node = ET.fromstring('''<span class="subEntry"><span class="x_xoh"><span class="l">甲乙</span>
    </span><span class="msDict"><span class="xrg">see another form</span></span></span>''')
    _, issues, child = extract(node, compound=True)
    assert not issues and not child.pronunciation
    assert child.sections["cross_reference"] == "see another form"
    node.remove(node[1])
    assert "missing senses" in extract(node, compound=True)[1]
