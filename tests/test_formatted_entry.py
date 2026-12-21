"""Synthetic whole-entry styling and full-text round trips."""
from html import unescape
import re

import pytest

from formatted_entry import formatted_entry


def text(markup):
    markup = re.sub(r"<summary[^>]*>.*?</summary>", "", markup)
    return unescape(re.sub("<[^>]*>", "", markup))


@pytest.mark.parametrize("word,raw", [
    ("word", "word | wərd | noun 1 first ▸ example 2 second ▸ more"),
    ("詞", "詞 cí ①名 詞語。測試 | 其他 ②動 例子"),
    ("example", "example\r\nsecond line\t  end  "),
    ("كلمة", "\u202bكلمة\u202c | abc | noun ① first ▸ next"),
    ("a | b |", "a | b | noun 1 number 2 other"),
    ("<script>", "<script> x < & > </script> ▸ </div> &#x7C;"),
    ("foo", "different spelling ▸ example for foo"),
])
def test_preserves_source_and_escapes_markup(word, raw):
    result = formatted_entry(word, raw)
    assert text(result) == raw
    assert "<details>" not in result and "<script>" not in result
    assert 'dir="auto"' in result


def test_long_body_is_stored_once_and_split_before_a_marker():
    raw = "term | sound | noun 1 example" + " ▸ a complete sentence." * 90 + " 2 last"
    html = formatted_entry("term", raw)
    assert html.count("<details>") == html.count("</details>") == 1
    assert text(html) == raw and text(html.split("<details>")[0]).rstrip().endswith(".")
    assert 100 <= len(text(html.split("<details>")[0])) <= 420
    assert html.count("last") == 1


def test_boundary_fallback_and_blank_handling():
    assert formatted_entry("missing", "  ") == ""
    raw = "種子。" * 240
    assert "<details>" in formatted_entry("種子", raw)
    assert "<details>" not in formatted_entry("x", "x" * 600)
    assert "<details>" not in formatted_entry("x", "a " * 280)


def test_style_marks_only_matching_word_and_genuine_number_series():
    html = formatted_entry("bar", "barista in 2025 ▸ a single example")
    assert "font-weight:650" not in html
    assert "2025" in html and html.count("padding-inline-start") == 1
    paired = formatted_entry("bar", "bar | sound | verb 1 open 2 close")
    assert "font-style:italic" in paired
    assert ">1</span>" in paired and ">2</span>" in paired


def test_compact_is_reversible_and_does_not_change_standard_output():
    raw = "leaf | li:f | noun 1 green blade ▸ a leaf falls 2 sheet of paper"
    result = formatted_entry("leaf", raw, compact=True)
    assert result.count("<details>") == 1
    assert text(result.split("<details>")[0]).endswith("green blade ")
    assert text(result) == raw
    assert "<details>" not in formatted_entry("leaf", raw)
    assert "<details>" not in formatted_entry("leaf", "leaf noun ▸ a leaf", compact=True)
    assert "<details>" in formatted_entry("leaf", "leaf " * 80, compact=True)


def test_kana_header_and_labels_preserve_inline_notes():
    raw = "あめ 【雨】 【弱い】light rain; 〖強い〗heavy rain ▸ 【note】 example"
    result = formatted_entry("雨", raw, compact=True)
    assert text(result) == raw
    assert ">あめ</span>" in result and ">【雨】</span>" in result
    assert ">【弱い】</span>" in result and ">〖強い〗</span>" in result
    assert ">【note】</span>" not in result


def test_japanese_repeated_headword_starts_a_section():
    raw = "はな 【花】 【植物】flower. 花 名詞〖模様〗floral motif."
    html = formatted_entry("花", raw)
    assert text(html) == raw
    assert ">花 名詞</span>" in html
