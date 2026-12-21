"""Compare selected field anchors written from saved raw text before looking at XML."""
import json
from pathlib import Path

from dictionary_sources import SOURCES
from structured import extract
from structured_lookup import Index, compact
from tools.language_lists import FOLDER
from tools.universal_audit import OUT
from tools.universal_replay import direction


def main():
    inventory = json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
    reports = {}
    for code, (word, expected) in json.loads((OUT / "anchors.json").read_text()).items():
        rows = (FOLDER / ("frequency_" + code + ".jsonl")).read_text().splitlines()
        row = next(row for row in map(json.loads, rows) if row["word"] == word)
        bundle, _, sides = SOURCES[row["dict_name"]]
        item, = [i for i in inventory if i["id"] == bundle]
        body, = Path("/System/Library/AssetsV2").glob(
            "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
        index = Index(body, bundle)
        root, status = index.resolve(word, direction(code, sides), row["raw"])
        if root is None:
            reports[code] = {"deferred": status}
            continue
        article = extract(root, bundle)
        if article.issues or compact(article.visible()) != compact(row["raw"]):
            reports[code] = {"deferred": "unaligned"}
            continue
        errors = [part for part, labels in expected.items()
                  if not all(any(compact(t) in compact(v) for v in article.values(part)) for t in labels)]
        reports[code] = dict(errors=errors, fields=len(expected))
    print(reports)
    (OUT / "anchor_checks.json").write_text(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
