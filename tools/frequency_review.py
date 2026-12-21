"""Audit packaged frequency outputs against independently aligned source XML."""
from collections import Counter
import json
from pathlib import Path
from html import unescape
import re

from formatter import render_entry
from profiles import CHINESE_SAMPLE
from tools.evaluate import compact
from tools.frequency_lists import OUT
from tools.index import session
from tools.noad import audit, visible
from tools.sdcc import select_candidate


def open_index(short):
    bundle = "com.apple.dictionary." + ("zh_CN.SDCC" if short == "SDCC" else "NOAD")
    item, = [d for d in json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
             if d["id"] == bundle]
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    return session(body, Path("datasets/index") / (short + ".sqlite"), bundle, item["version"])


def classify(index, row):
    if not row["raw"]:
        return "miss", ""
    roots = [root for kind, root in index.find(row["query"]) if kind == "exact"]
    if row["profile"] == "noad_respelling":
        matches = [r for r in map(audit, roots) if compact(visible(r)) == compact(row["raw"])]
        if len(matches) != 1:
            return "unverified", ""
        readings = [f["text"].strip() for f in matches[0]["fields"]
                    if f["field"] == "respelling" and not f["scope"]]
        if not row["output"]:
            return "deferred", ""
        value = unescape(re.sub("<[^>]+>", "", row["output"]))
        return ("exact" if readings == [value] else "different"), readings
    entry, status = select_candidate(roots, row["raw"])
    if entry is None:
        return status, ""
    if row["parts"] == ["pinyin"]:
        expected = entry.pronunciation
        value = unescape(re.sub("<[^>]+>", "", row["output"]))
        return ("exact" if expected == value else "different"), expected
    expected = render_entry(entry, set(row["parts"]), CHINESE_SAMPLE)
    return ("exact" if expected == row["output"] else "different"), expected


def main():
    results = {}
    for short, pattern in [("SDCC", "*xiandai*.jsonl"), ("NOAD", "*respelling*.jsonl")]:
        with open_index(short) as index:
            for path in sorted(OUT.glob(pattern)):
                counts = Counter()
                review = []
                for line in path.read_text().splitlines():
                    row = json.loads(line)
                    status, expected = classify(index, row)
                    counts[status] += 1
                    if status == "different":
                        review.append(dict(word=row["word"], expected=expected, actual=row["output"]))
                print(path.stem, counts, [r["word"] for r in review][:8])
                results[path.stem] = dict(counts=counts, review=review)
    (OUT / "xml_checks.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
