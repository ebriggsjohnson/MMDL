"""Prioritize manual review without changing which dictionaries users can select."""
from collections import Counter
from html import unescape
import json
import re

from tools.universal_audit import OUT

# Working priorities for development, not a ranking or a runtime allowlist.
FOCUS = {"zh_cn", "zh_tw", "en", "es", "fr", "de", "ja", "ko", "it", "pt", "ar", "ru"}


def included(name):
    stem = name.removesuffix(".jsonl")
    return (stem in {"frequency_" + code for code in FOCUS} or
            stem in {"pairs_" + a + "_" + b for a in FOCUS for b in FOCUS})


def visible(html):
    return "".join(unescape(re.sub("<[^>]*>", "", html)).split())


def main():
    results = {k: v for path in (OUT / "replay").glob("*.json")
               for k, v in json.loads(path.read_text())["results"].items() if included(k)}
    alternatives = {k: [r for r in v["review"] if r["comparison"] == "another_entry"]
                    for k, v in results.items() if v["counts"].get("difference_another_entry")}
    checks = json.loads((OUT.parent / "frequency/xml_checks.json").read_text())
    differences = {}
    for name, check in checks.items():
        if "xiandai" not in name:
            continue
        for row in check["review"]:
            xml, plain = visible(row["expected"]), visible(row["actual"])
            category = ("same_text" if xml == plain else "xml_contains_output" if plain in xml
                        else "output_contains_xml" if xml in plain else "different_text")
            differences.setdefault(category, []).append(row["word"])
    print(len(results), "routes", {k:len(v) for k,v in alternatives.items()})
    print({k:len(v) for k,v in differences.items()})
    (OUT / "study_review.json").write_text(json.dumps(dict(
        focus=sorted(FOCUS), totals=sum((Counter(v["counts"]) for v in results.values()), Counter()),
        alternatives=alternatives, chinese=differences), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
