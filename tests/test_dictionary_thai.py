"""Synthetic Thai lookup controls. No installed dictionary required."""
from xml.etree import ElementTree as ET

from dictionary_thai import BUNDLE, resolve_thai
from structured import extract


class Index:
    bundle = BUNDLE

    def __init__(self, title="ก"):
        self.titles = {title: [0]}
        self.root = ET.fromstring(f"""
        <entry><b class="hwg x"><b class="hw">{title}<i class="gp ty_hom">2</i></b>
        <b class="hvg"><b class="hv">กง </b></b></b>
        <b class="trans">parent</b>
        <b class="drvb x"><b class="drvsec x">
        <b class="drvg"><b class="drv">กข</b><b class="dvg"><b class="dv">กจ</b></b></b>
        <b class="gramb"><b class="ps">noun</b><b class="trans">target</b></b></b>
        <b class="drvsec"><b class="drvg"><b class="drv">กขค</b></b>
        <b class="trans">neighbor</b></b></b></entry>""")

    def read(self, offsets, direction):
        assert direction == "th-en"
        return [self.root for _ in offsets]

    def raw(self):
        return extract(self.root, BUNDLE).visible()


def test_thai_derivative_isolated_even_for_prefix_parent():
    for title in ("ก", "ก-"):
        index = Index(title)
        raw = index.raw()
        result = resolve_thai(index, "กข", "th-en", raw)
        article = extract(result, BUNDLE)
        assert article.values("headword") == ["กข"]
        assert article.values("variants") == ["กจ"]
        assert article.values("pos") == ["noun"]
        assert article.values("definitions") == ["target"]
        assert extract(index.root, BUNDLE).values("headword") == [title]
        assert resolve_thai(index, "กง", "th-en", raw) is index.root


def test_requires_matching_live_text_direction_dictionary_and_explicit_form():
    index = Index()
    raw = index.raw()
    for word, direction, text in [
        ("กข", "th-en", None), ("กข", "en-th", raw), ("กข", "th-en", raw + "other"),
        ("กขคง", "th-en", raw), ("target", "th-en", raw),
    ]:
        assert resolve_thai(index, word, direction, text) is None
    index.bundle = "other"
    assert resolve_thai(index, "กข", "th-en", raw) is None


def test_rejects_hidden_or_ambiguous_derivatives_and_duplicate_parents():
    index = Index()
    index.titles["ก"].append(1)
    assert resolve_thai(index, "กข", "th-en", index.raw()) is None
    index.titles["ก"].pop()
    index.root[2].append(index.root[2][0])
    assert resolve_thai(index, "กข", "th-en", index.raw()) is None
    index.root[2].set("hidden", "true")
    assert resolve_thai(index, "กข", "th-en", index.raw()) is None


def test_nested_derivative_only_for_verified_korean_layout():
    from dictionary_thai import explicit_form
    root = ET.fromstring("""<entry><b class="gramb"><b class="semb">
    <i class="trans">parent</i><b class="drvsec"><b class="drvg"><i class="drv">form</i></b>
    <i class="trans">specific</i></b></b></b></entry>""")
    assert explicit_form(root, "form") is None
    child = extract(explicit_form(root, "form", korean=True))
    assert child.values("headword") == ["form"]
    assert child.values("definitions") == ["specific"]
