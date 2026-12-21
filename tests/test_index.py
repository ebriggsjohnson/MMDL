import struct
import zlib

import pytest

from tools.index import build, lookup_batch, session


def block(*rows):
    data = bytearray()
    for ident, title, content in rows:
        xml = (f'<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" '
               f'id="{ident}" d:title="{title}">{content}</d:entry>').encode()
        data.extend(struct.pack("<I", len(xml)) + xml)
    packed = zlib.compress(data)
    return struct.pack("<III", len(packed)+8, len(packed)+4, len(data)) + packed


@pytest.fixture
def source(tmp_path):
    body = tmp_path / "Body.data"
    data = block(("a", "jump", '<span class="inf other">leapt</span>'
                  '<span hidden="true"><span class="inf">secret</span></span>'),
                 ("b", "leapt", '<a href="x-dictionary:r:a:test">see jump</a>'))
    data += block(("c", "leapt", "second"),
                  ("d", "", '<html xmlns="http://www.w3.org/1999/xhtml"/>'))
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    return body, tmp_path / "test.sqlite", "test", "1"


def test_index_candidates_and_reference(source):
    build(*source)
    with session(*source) as index:
        hits = index.find("leapt")
        assert [(kind, root.get("id")) for kind, root in hits] == [
            ("exact", "b"), ("exact", "c"), ("inflection", "a")]
        assert hits[0][1].find("a").get("href") == "x-dictionary:r:a:test"
        assert not index.find("") and not index.find("secret")
        assert index.find("d", by_id=True)[0][1][0].tag == "{http://www.w3.org/1999/xhtml}html"


def test_batch_fallback_and_atomic_rebuild(source):
    body, target, bundle, version = source
    with lookup_batch(*source, str.upper) as lookup:
        assert lookup("jump") == "JUMP"
    assert not target.exists()
    build(*source)
    original = target.read_bytes()
    with lookup_batch(*source, str.upper) as lookup:
        assert lookup("miss") == "MISS"
        assert lookup("jump")[0][0] == "exact"
    with lookup_batch(body, target, bundle, "2", str.upper) as lookup:
        assert lookup("jump") == "JUMP"
    body.write_bytes(body.read_bytes()[:-1])
    with lookup_batch(*source, str.upper) as lookup:
        assert lookup("jump") == "JUMP"
    with pytest.raises(ValueError):
        build(*source)
    assert target.read_bytes() == original
    target.write_bytes(b"invalid")
    with lookup_batch(*source, str.upper) as lookup:
        assert lookup("jump") == "JUMP"


def test_exact_direction_homographs_and_no_reverse_fallback(tmp_path):
    data = block(("e_a", "same", '<span class="inf">plural</span>'),
                 ("f_b", "same", "first"), ("f_c", "same", "second"),
                 ("e_d", "alone", "one"), ("none", "same", "unsupported"))
    body = tmp_path / "Body.data"
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    params = body, tmp_path / "fr.sqlite", "com.apple.dictionary.OxfordFrench", "1"
    build(*params)
    with session(*params) as index:
        assert [r.get("id") for r in index.exact("same", "fr-en")] == ["f_b", "f_c"]
        assert [r.get("id") for r in index.exact("same", "en-fr")] == ["e_a"]
        assert not index.exact("same", "unknown")
        assert not index.exact("alone", "fr-en")
        assert not index.exact("plural", "en-fr")
        assert not index.exact("Same", "en-fr")


def test_directional_prefers_exact_and_preserves_ambiguous_keys(tmp_path):
    from tools.alternate_keys import PONS

    def head(normalized):
        return f'<span class="hwg"><span class="hw" normalized="{normalized}">demo</span></span>'

    data = block(("d_1", "Mạr", head("Mar")), ("d_2", "Mar", head("Mar")),
                 ("f_1", "démo[s]", head("démo[s]")), ("d_3", "démo", head("démo")),
                 ("d_4", "Fọrm", head("Form")), ("d_5", "Fo̱rm", head("Form")))
    body = tmp_path / "Body.data"
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    params = body, tmp_path / "pons.sqlite", PONS, "1.0"
    build(*params)
    with session(*params) as index:
        def ids(word, direction):
            return [(kind, r.get("id")) for kind, r in index.directional(word, direction)]
        assert ids("Mar", "de-fr") == [("exact", "d_2")]
        assert [r.get("id") for _, r in index.directional(
            "Mar", "de-fr", include_secondary=True)] == ["d_2", "d_1"]
        assert ids("démo", "fr-de") == ids("démos", "fr-de") == [("optional", "f_1")]
        assert ids("démo", "de-fr") == [("exact", "d_3")]
        assert ids("Form", "de-fr") == [("normalized", "d_4"), ("normalized", "d_5")]
        assert not ids("form", "de-fr") and not ids("demo", "fr-de")
        assert not ids("Form", "fr-de") and not index.exact("Form", "de-fr")


def test_punjabi_script_keys_require_paired_visible_heads(tmp_path):
    from tools.alternate_keys import PUNJABI
    heads = ('<span class="hwg"><span class="hw" script="gurmukhi">ਕ<span>1</span></span>'
             '<span class="hw" script="shahmukhi">ک</span></span>')
    data = block(("p_a", "ਕ • ک", heads), ("e_b", "ਕ • ک", heads),
                 ("p_c", "ਕ • ک", heads.replace('class="hwg"', 'class="hwg" hidden="true"')),
                 ("p_d", "other", heads))
    body = tmp_path / "Body.data"
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    params = body, tmp_path / "pa.sqlite", PUNJABI, "1.0"
    build(*params)
    with session(*params) as index:
        for word, script in (("ਕ", "gurmukhi"), ("ک", "shahmukhi")):
            assert [(k, r.get("id")) for k, r in index.directional(word, "pa-en")] == [(script, "p_a")]
            assert not index.directional(word, "en-pa")
            assert not index.exact(word, "pa-en")


def test_secondary_spellings_are_opt_in_and_follow_primary_hits(tmp_path):
    from tools.alternate_keys import PUNJABI
    from tools.trace_lookup import trace
    heads = ('<span class="hwg"><span class="hw" script="gurmukhi">a</span>'
             '<span class="hw" script="shahmukhi">b</span>'
             '<span class="hvg"><span class="hv" script="gurmukhi">x</span>'
             '<span class="hv" script="gurmukhi" hidden="true">z</span></span></span>')
    data = block(("p_a", "a • b", heads), ("p_b", "x • b", heads.replace(">a<", ">x<")))
    body = tmp_path / "Body.data"
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    params = body, tmp_path / "pa.sqlite", PUNJABI, "1.0"
    build(*params)
    with session(*params) as index:
        assert [r.get("id") for _, r in index.directional("x", "pa-en")] == ["p_b"]
        hits = index.directional("x", "pa-en", include_secondary=True)
        assert [(k, r.get("id")) for k, r in hits] == [("gurmukhi", "p_b"), ("variant", "p_a")]
        assert not index.directional("x", "en-pa", include_secondary=True)
        assert not index.directional("z", "pa-en", include_secondary=True)
    rows = [dict(word="x", raw="a b x"), dict(word="x", raw="a b")]
    trace(PUNJABI, rows, [f'<entry>{heads}</entry>'])
    assert len(rows[0]["matches"]) == 1
    assert not rows[1]["matches"]


def test_structured_redirect_follows_unique_target_only_in_selected_direction(tmp_path):
    from structured_lookup import Index
    bundle = "com.apple.dictionary.OxfordSpanish"
    def redirect(ident, title):
        return (f'<span class="xrg" d:def="1"><a href="x-dictionary:r:{ident}:{bundle}" '
                f'title="{title}">see other</a></span>')
    data = block(("s_page", "appendix", '<html xmlns="http://www.w3.org/1999/xhtml">extra</html>'),
                 ("e_1", "token", '<span class="trans">unrelated</span>'),
                 ("s_1", "token", redirect("s_2", "base")),
                 ("s_2", "base", '<span class="df">meaning</span>'),
                 ("s_3", "base", '<span class="df">alternative</span>'),
                 ("s_4", "cross", redirect("e_1", "token")),
                 ("s_5", "unclear", redirect("s_2","base")+redirect("s_3","base")))
    body = tmp_path / "Body.data"
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    index = Index(body, bundle)
    assert index.lookup("appendix", "es-en", None, {"other"}) == ("", "missing")
    result, status = index.lookup("token", "es-en", "unrelated", {"definitions"})
    assert "→ base" in result
    assert status == "redirect" and "meaning" in result and "unrelated" not in result
    assert "unrelated" in index.lookup("token", "en-es", "unrelated", {"definitions"})[0]
    assert index.lookup("base", "es-en", None, {"definitions"}) == ("", "ambiguous")
    for word in ["cross", "unclear"]:
        assert not index.lookup(word, "es-en", None, {"definitions"})[0]
    body.write_bytes(b"changed")
    with pytest.raises(ValueError):
        index.resolve("token", "es-en", "")


def test_reference_scope_and_duplicate_identity(tmp_path):
    from structured_lookup import Index
    bundle = "com.apple.dictionary.OxfordSpanish"

    def link(number, ident="s_0", title="base"):
        return (f'<span class="xrg" d:def="{number}"><a href="x-dictionary:r:{ident}:{bundle}" '
                f'title="{title}">reference</a></span>')

    data = block(("s_0", "base", '<span class="ps">feminine noun</span><span class="df">gloss</span>'),
                 ("s_1", "repeat", link(1) + link(2)),
                 ("s_2", "multiple", link(1) + link(2, "s_3", "other")),
                 ("s_3", "other", '<span class="df">alternative</span>'),
                 ("s_4", "context", '<span class="exg">' + link(1) + '</span>'),
                 ("s_5", "conflict", '<span class="ps">adjective</span>' + link(1)),
                 ("s_6", "mixed", link(1) + link(2, "s_0", "different")))
    body = tmp_path / "Body.data"
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    index = Index(body, bundle)
    result, status = index.lookup("repeat", "es-en", "", {"definitions"})
    assert status == "redirect" and result.count("gloss") == 1
    for word in ("multiple", "context", "conflict", "mixed"):
        assert not index.lookup(word, "es-en", "", {"definitions"})[0]
        assert "reference" in index.lookup(word, "es-en", "", {"references"})[0]


def test_target_sense_isolated_from_neighboring_glosses(tmp_path):
    from structured_lookup import Index
    bundle = "com.apple.dictionary.te-en.oup"
    ident = "t_id00000000-1111-2222-3333-444444444444"
    href = f"x-dictionary:r:t_base:{bundle}#xpointer(//*[@id='{ident}'])"
    data = block(("t_base", "base", '<span class="df">neighbor</span>'
                  f'<span class="encl" id="{ident}"><span class="df">intended</span></span>'),
                 ("t_form", "form", f'<span class="xrg" d:def="1"><a href="{href}" title="base">ref</a></span>'))
    body = tmp_path / "Body.data"
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    value, status = Index(body, bundle).lookup("form", "te-en", "", {"definitions"})
    assert status == "redirect" and "intended" in value and "neighbor" not in value


def test_linked_translation_includes_only_selected_readings(tmp_path):
    from structured_lookup import Index
    bundle = "com.apple.dictionary.zh_CN-en.OCD"
    data = block(("e_link", "link", f'<span class="xrg" d:def="1"><a href="x-dictionary:r:e_base:{bundle}" title="base">ref</a></span>'),
                 ("e_base", "base", '<span class="trg"><span class="trans">target</span>'
                  '<span class="trans ty_pinyin">sound</span></span>'
                  '<span class="exg"><span class="ex">sentence</span><span class="trg">'
                  '<span class="trans">example</span><span class="trans ty_pinyin">other</span>'
                  '</span></span>'))
    body = tmp_path / "Body.data"
    body.write_bytes(bytes(64) + struct.pack("<I", 32+len(data)) + bytes(28) + data)
    index = Index(body, bundle)
    out, status = index.lookup("link", "en-zh", "", {"definitions", "definition_reading"})
    assert status == "redirect" and "→ base" in out
    assert "sound" in out and "other" not in out and "target" in out
    assert "sound" not in index.lookup("link", "en-zh", "", {"definitions"})[0]
    for field, expected in (("definition_reading", "sound"), ("example_reading", "other"),
                            ("examples", "sentence"), ("example_translation", "example")):
        result, kind = index.lookup("link", "en-zh", "", {field})
        assert kind == "redirect" and "→" not in result
        assert result == f'<span class="mmdl-{field}">{expected}</span>'
