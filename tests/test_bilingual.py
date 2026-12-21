from xml.etree import ElementTree as ET

from tools.bilingual import audit, reviewed_values


def entry(body, ident="e_test"):
    return ET.fromstring(f"""<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng"
        d:title="demo" lang="zh-cmn-Hans" id="{ident}"><span class="hw">demo</span>
        <span class="gramb"><span class="ps">noun</span>{body}</span></d:entry>""")


def test_direction_uses_bundle_ids_not_shared_language_tag():
    assert audit(entry("", "z_test"))["direction"] == "zh-en"
    assert audit(entry(""))["direction"] == "en-zh"
    assert "unknown direction" in audit(entry("", "unknown"))["issues"]


def test_bilingual_example_readings_and_sense_ownership():
    body = """<span class="semb"><span class="trg"><span class="trans">甲</span>
    <span class="trans ty_pinyin">jiǎ</span></span>
    <span class="exg"><span class="ex">first</span><span class="trg">
    <span class="trans">甲句</span><span class="trans ty_pinyin">jiǎjù</span></span>
    </span></span><span class="semb"><span class="trg"><span class="trans">乙</span>
    </span><span class="exg"><span class="con">second</span>
    <span class="trg"><span class="trans">乙句</span></span></span></span>"""
    report = audit(entry(body))
    assert not report["issues"]
    assert reviewed_values(report) == dict(direction="en-zh", example_senses=[1, 2], reading=["jiǎ"], pos=["noun"],
        translation=["甲", "乙"], examples=[["first", "甲句"], ["second", "乙句"]])
    first, second = report["examples"]
    assert first["scope"][:-1] != second["scope"][:-1]
    reading, = [f for f in report["fields"] if f["field"] == "example_reading"]
    assert reading["scope"][:-1] == first["scope"]


def test_unpaired_examples_are_not_combined_across_groups():
    report = audit(entry("""<span class="semb"><span class="exg"><span class="ex">a</span>
        </span><span class="exg"><span class="trg"><span class="trans">b</span></span>
        </span></span>"""))
    assert "incomplete example" in report["issues"]
    assert "missing translation" in report["issues"]
    assert report["examples"][0]["target"] == []


def test_reference_and_phrase_entries_do_not_invent_direct_translations():
    ref = audit(entry('<span class="xrg">see <a>other</a></span>'))
    assert ref["content"] == "reference_only" and not ref["issues"]
    assert not reviewed_values(ref)["translation"]
    phrase = audit(entry("""<span class="semb"><span class="exg">
        <span class="ex">the demo</span><span class="trg">
        <span d:def="1" class="trans">示例</span></span></span></span>"""))
    assert phrase["content"] == "phrase_only" and not phrase["issues"]
    assert not reviewed_values(phrase)["translation"]
    assert reviewed_values(phrase)["examples"] == [["the demo", "示例"]]


def test_standalone_context_and_principal_translation_stay_distinct():
    note = '<span class="cn"><span class="cnttl">Title</span><span class="cntxt">Context</span></span>'
    context = audit(entry(note))
    assert context["content"] == "context_only" and not context["issues"]
    assert not reviewed_values(context)["translation"]
    combined = audit(entry('<span class="trgg"><span class="efg"><span class="ef">expanded</span>'
                           '</span><span class="trg"><span class="trans">词</span></span></span>' + note))
    assert combined["content"] == "direct"
    assert reviewed_values(combined)["translation"] == ["词"]
    assert any(f["field"] == "expansion" for f in combined["fields"])


def test_expansion_only_is_not_a_translation():
    report = audit(entry('<span class="efg"><span class="ef">example phrase</span></span>'))
    assert report["content"] == "expansion_only" and not report["issues"]
    assert not reviewed_values(report)["translation"]


def test_gloss_and_phrase_reference_are_not_translation_text():
    gloss = audit(entry('<span class="semb"><span class="trg"><span class="gl">[note]</span></span></span>'))
    assert gloss["content"] == "gloss_only"
    assert not reviewed_values(gloss)["translation"]
    ref = audit(entry('<span class="semb"><span class="exg"><span class="ex">a phrase</span>'
                      '<span class="xrg">see other</span></span></span>'))
    assert not ref["issues"] and ref["content"] == "phrase_reference"
    assert ref["examples"][0]["references"] == ["see other"]
    assert ref["examples"][0]["target"] == []


def test_missing_target_does_not_borrow_sibling_link_or_translation():
    report = audit(entry('<span class="semb"><span class="exg"><span class="ex">orphan</span>'
                         '</span><span class="xrg">see other</span></span>'
                         '<span class="semb"><span class="exg"><span class="ex">paired</span>'
                         '<span class="trg"><span class="trans">target</span></span></span></span>'))
    assert "incomplete example" in report["issues"]
    first, second = report["examples"]
    assert first["target"] == first["references"] == []
    assert second["target"] == ["target"]


def test_grouped_sense_checks_detect_crossed_examples():
    from tools.sense_checks import check, meanings
    body = ''.join(f'<span class="semb"><span class="trg"><span class="trans">{word}</span>'
                   f'</span><span class="exg"><span class="ex">{example}</span>'
                   '<span class="trg"><span class="trans">t</span></span></span></span>'
                   for word, example in [("one", "a"), ("two", "b")])
    senses = meanings(audit(entry(body)), True)
    assert not check([("noun", "one", ["a"]), ("noun", "two", ["b"])], senses)
    assert check([("noun", "one", ["b"]), ("noun", "two", ["a"])], senses) == [
        "1 examples", "2 examples"]


def test_visible_inline_image_requires_review_even_in_a_known_field():
    xml = '<span class="semb"><span class="trg"><span class="trans">part<img class="glyph"/></span></span></span>'
    assert "image" in audit(entry(xml))["issues"]
    assert "image" not in audit(entry(xml.replace("<img ", '<img hidden="true" ')))["issues"]


def test_pair_check_rejects_swapped_translations():
    from tools.paired_checks import check_pairs
    examples = ''.join(f'<span class="exg"><span class="ex">{source}</span>'
                       f'<span class="trg"><span class="trans">{target}</span></span></span>'
                       for source, target in [("first", "two"), ("second", "one")])
    report = audit(entry('<span class="semb"><span class="trg"><span class="trans">meaning'
                         '</span></span>' + examples + '</span>'))
    labels = [("noun", "meaning", [("first", "one"), ("second", "two")])]
    assert check_pairs(labels, report) == ["pair 1 target", "pair 2 target"]
