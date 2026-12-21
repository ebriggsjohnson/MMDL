from xml.etree import ElementTree as ET

from tools.alternate_keys import PONS, alternate_keys
from tools.body import NS


def keys(text, ident="f_test", bundle=PONS):
    entry = ET.Element("entry", {NS + "title": text, "id": ident})
    header = ET.SubElement(entry, "span", {"class": "hwg"})
    ET.SubElement(header, "span", {"class": "hw", "normalized": text})
    return alternate_keys(bundle, entry)


def test_optional_words_and_paired_inflections():
    assert keys("demo [de] test") == {"demo test": "optional", "demo de test": "optional"}
    assert keys("au[x] mot[s]") == {"au mot": "paired", "aux mots": "paired"}
    assert not keys("au[x] mot[s]", "d_test")
    assert not keys("a[b] c[d]")
    assert not keys("a[b")
    assert not keys("mot[s]", bundle="com.apple.dictionary.OxfordFrench")
