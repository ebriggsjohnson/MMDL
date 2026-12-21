"""Synthetic controls for the field audit, independent of installed XML."""
from xml.etree import ElementTree as ET

from structured import Article, Fragment
from tools.east_asia_review import check_fields


def test_header_audit_detects_repeated_pronunciation_and_number():
    root = ET.fromstring("""
    <div><b class="hw">甲<i class="gp ty_hom"> 2</i></b>
    <p class="pr"><i class="ph ty_jyutping">gaap3</i>
    <i class="ph ty_jyutping_sup">gaap³</i></p></div>""")
    article = Article([Fragment("headword", (), 0, "甲 2"),
                       Fragment("pronunciation", (), 0, "gaap3"),
                       Fragment("pronunciation", (), 0, "gaap³")])
    found = {"homograph", "alternate_jyutping"}
    assert check_fields(root, "", article) == found | {"number_in_headword", "repeated_jyutping"}
    article.fragments[0].text = "甲"
    article.fragments.pop()
    assert check_fields(root, "", article) == found


def test_form_audit_checks_dictionary_and_field():
    root = ET.fromstring("""
    <div><p class="fg">【<i class="f"><b>海</b></i>】</p>
    <p class="frmg"><b class="frm">seas</b></p></div>""")
    bundle = "com.apple.dictionary.ja.Daijirin"
    article = Article()
    assert check_fields(root, "", article) == {"inflection", "missing_inflection"}
    assert "missing_written_form" in check_fields(root, bundle, article)
    article.fragments.extend([Fragment("variants", (), 0, "海"),
                              Fragment("inflections", (), 0, "seas")])
    assert check_fields(root, bundle, article) == {"written_form", "inflection"}
