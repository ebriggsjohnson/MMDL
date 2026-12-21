"""Curated dictionary packs: identity and defaults, separate from parser rules.

A pack targets a dictionary, not an entire language. Add its recipe to
profiles.py and regression entries to tests/fixtures before adding a pack
here. Unknown dictionaries always receive the whole-entry preset.
"""

PACKS = {
    "xiandai_hanyu": {
        "name": "现代汉语规范词典",
        "dictionary_names": ["现代汉语规范词典", "現代漢語規範詞典"],
        "language": "Chinese",
        "script": "Simplified",
        "profile": "xiandai_hanyu_sample",
        "parts": ["pos", "definitions", "examples"],
        "samples": "tests/fixtures/xiandai_hanyu.json",
    },
    "noad": {
        "name": "New Oxford American Dictionary",
        "dictionary_names": ["New Oxford American Dictionary"],
        "language": "English",
        "script": "",
        "profile": "whole_entry",
        "optional_profiles": ["noad_respelling"],
        "parts": ["definitions"],
        "samples": "tests/fixtures/noad.json",
    },
    "whole_entry": {
        "name": "Whole entry",
        "dictionary_names": [],
        "language": "Not identified",
        "script": "",
        "profile": "whole_entry",
        "parts": ["definitions"],
        "samples": "tests/fixtures/whole_entry.json",
    },
}


def pack_for_dictionary(name: str) -> dict:
    for pack in PACKS.values():
        if name in pack["dictionary_names"]:
            return pack
    return PACKS["whole_entry"]


def recommended_sources(names):
    """Prefer a curated pack, then general dictionaries with verified sample coverage."""
    general = {"New Oxford American Dictionary", "牛津粵英雙語詞典", "譯典通英漢雙向字典"}
    return sorted(names, key=lambda name: (pack_for_dictionary(name)["profile"] == "whole_entry",
                                           name not in general, name.casefold()))
