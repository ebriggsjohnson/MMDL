from tools.directions import route
from tools.probe_directions import compare


def test_bundle_specific_direction_markers():
    prefix = "com.apple.dictionary."
    assert route(prefix + "ja-en.WISDOM", "WDJE01test") == "ja-en"
    assert route(prefix + "ja-en.WISDOM", "WDEJ_test") == "en-ja"
    assert route(prefix + "zhs-ja.Crown", "j_test") == "ja-zh"
    assert route(prefix + "fr-de.oup", "d_test") == "de-fr"
    assert route(prefix + "OxfordGerman", "d_test") == "de-en"
    assert route(prefix + "zh_HK-en.idioms.cp", "zh-en-01") == "zh-Hant-en"
    assert route(prefix + "yue-en.cp", "e_test") == "unknown"
    assert route(prefix + "other", "e_test") == "unknown"


def test_identical_visible_strings_cannot_select_direction():
    choices = [dict(xml='<entry>a<span hidden="true">x</span>b</entry>', direction=d)
               for d in ("en-fr", "fr-en")]
    assert compare("a b", choices) == ("ambiguous", ["en-fr", "fr-en"])
    assert compare("a", choices) == ("different", [])
    assert compare(None, choices) == ("miss", [])
