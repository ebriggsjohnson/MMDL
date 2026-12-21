import io
import struct
import zlib

import pytest

from profiles import CHINESE_SAMPLE
from tools.annotate import evidence
from tools.body import records
from tools.evaluate import evaluate, reference

XML = """<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" d:title="词">
<span class="hg"><span class="ph">cí</span></span>
<span class="sg"><span class="se1"><span class="se2"><span class="pos">名</span>
<span class="msDict"><span class="df">一段。补充。</span><span class="ex">好词</span>
</span></span></span></span></d:entry>"""
ROW = dict(word="词", raw="词 cí 名 一段。补充。好词", xml=XML)


def test_compressed_records_and_invalid_size():
    xml = XML.encode()
    data = struct.pack("<I", len(xml)) + xml
    compressed = zlib.compress(data)
    size = len(compressed)
    block = struct.pack("<III", size+8, size+4, len(data)) + compressed
    header = bytes(64) + struct.pack("<I", 32+len(block)*2) + bytes(28)
    assert list(records(io.BytesIO(header+block*2))) == [xml, xml]
    with pytest.raises(ValueError):
        list(records(io.BytesIO(header+bytes(12))))


def test_alignment_and_unscored_rows():
    different = dict(ROW, raw=ROW["raw"]+"额外")
    assert reference(different) is None
    assert evidence(ROW)["groups"][0]["senses"][0]["examples"] == ["好词"]
    result = evaluate(dict(meta=dict(bundle="com.apple.dictionary.zh_CN.SDCC"),
                           entries=[ROW, different, dict(ROW, raw=None)]), CHINESE_SAMPLE)
    assert result["counts"] == dict(total=3, scored=1, exact=1, unscored=1, miss=1)


def test_reviewed_override_and_omission_diagnostic():
    reviewed = reference(ROW)
    reviewed["senses"][0]["examples"] = []
    result = evaluate(dict(meta={}, entries=[dict(ROW, reviewed=reviewed)]), CHINESE_SAMPLE)
    assert result["review"][0]["errors"] == ["examples"]


def test_compare_rejects_different_inputs_and_flags_loss():
    from tools.evaluate import compare
    from entry_parser import ParsedEntry
    data = dict(meta=dict(bundle="com.apple.dictionary.zh_CN.SDCC"), entries=[ROW])
    before = evaluate(data, CHINESE_SAMPLE)
    after = evaluate(data, CHINESE_SAMPLE, lambda *args: ParsedEntry())
    assert ("词", "possible_loss") in compare(before, after)["regressed"]
    with pytest.raises(ValueError):
        compare(before, dict(after, capture="different"))


def test_localized_apple_dictionary_uncompressed_records():
    xml = XML.encode()
    block = struct.pack("<II", len(xml) + 4, len(xml)) + xml
    header = bytes(64) + struct.pack("<I", 32 + len(block)*2) + bytes(28)
    assert list(records(io.BytesIO(header + block*2))) == [xml, xml]
    with pytest.raises(ValueError):
        list(records(io.BytesIO(header + block + block[:-1])))


def test_census_resume_and_invalidation(tmp_path, monkeypatch):
    import json
    from tools import census

    def body(xml):
        block = struct.pack("<II", len(xml)+4, len(xml)) + xml
        return bytes(64) + struct.pack("<I", 32+len(block)) + bytes(28) + block

    path = tmp_path / "Body.data"
    path.write_bytes(body(XML.replace('class="sg"', 'class="sg" hidden="true"').encode()))
    args = (path, "test", 1, "1", tmp_path)
    first = census.process(*args)
    report = json.loads((tmp_path / first["file"]).read_text())
    assert report["counts"]["hidden"]["df"] == 1
    assert report["examples"]["layouts"]["msDict>df/ex"] == 1
    assert report["counts"]["entries_with_class"]["pos"] == 1
    with monkeypatch.context() as patch:
        patch.setattr(census, "scan", lambda _: pytest.fail("unexpected rescan"))
        assert census.process(*args) == first
    path.write_bytes(body(b"<d:entry>"))
    assert census.process(*args)["errors"] == 1
    with pytest.raises(ValueError, match="Inventory mismatch"):
        census.process(path, "test", 2, "1", tmp_path)


def test_family_does_not_hide_mixed_layouts():
    from tools.families import family
    assert family({"msDict": 100, "synList": 90}, 100) == "synList"
    assert family({"msDict": 30, "gramb": 70}, 100) == "mixed"
    assert family({"gramb": 99}, 100) == "gramb"
    assert family({}, 100) == "review"


def test_layout_inspection_selects_record_ordinal():
    from tools.inspect_layout import select
    report = {"counts": {"layouts": {"entry>a": 1, "entry>b": 2}},
              "examples": {"layouts": {"entry>a": 7, "entry>b": 4}}}
    assert select(report, "entry", True) == ("entry>a", 1, 7)
    assert select(report, "entry", False) == ("entry>b", 2, 4)


def test_hidden_compound_projection_is_dictionary_specific():
    from xml.etree import ElementTree as ET
    from tools.trace_layouts import projections
    root = ET.fromstring('<entry>A<span hidden="true" class="subEntryBlock t_compounds">B</span>'
                         '<span hidden="true">C</span>D</entry>')
    assert dict(projections("com.apple.dictionary.zh_TW.wn", root)) == {
        "visible": "AD", "compound_links": "ABD"}
    assert dict(projections("other", root)) == {"visible": "AD"}
    assert root[0].get("hidden") == "true"


def test_frequency_bands_keep_original_rank_and_ignore_punctuation(tmp_path):
    from tools.frequency_anki import sample
    path = tmp_path / "list.txt"
    path.write_text("! 10\n" * 499 + "one 9\n" + ". 8\n" * 4499 + "two 7\nthree 6\n")
    assert [(r["word"], r["rank"]) for r in sample(path, 1)] == [
        ("one", 500), ("two", 5000), ("three", 5001)]


def test_language_report_separates_lookup_misses_from_output_errors():
    from tools.language_report import summarize
    rows = [dict(raw=None, output="", errors=[]),
            dict(raw="word", output="word", errors=["persistence"]),
            dict(raw="a" * 1000, output="long", errors=[])]
    assert summarize(rows) == (3, 2, 502, 1, 0, 1)


def test_form_review_does_not_guess_sense_or_compare_two_misses():
    from tools.inflection_examples import classify
    assert classify(None, None) == "No result"
    assert classify("", "another") == "Base unavailable"
    assert classify("entry", "entry") == "Same text"
    assert classify("entry", "entry plus usage") == "Different text"
