"""Compare a conservative text-only NOAD header parser with XML respellings."""
import argparse
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from entry_parser import noad_respelling
from tools.body import NS, records
from tools.noad import audit, visible

FOLDER = Path("datasets/step5/english")


def check(root, raw, counts, errors):
    report = audit(root)
    expected = [f["text"].strip() for f in report["fields"]
                if f["field"] == "respelling" and not f["scope"]]
    word = root.get(NS+"title", "")
    text = visible(report)
    if raw is None:
        raw = text
    if "".join(raw.split()) != "".join(text.split()):
        counts["unaligned_emitted" if noad_respelling(word, raw) else "unaligned"] += 1
        return
    value = noad_respelling(word, raw)
    if not value:
        counts["deferred" if expected else "absent"] += 1
    elif expected == [value]:
        counts["exact"] += 1
    else:
        counts["wrong"] += 1
        if len(errors) < 20:
            errors.append([word, value, expected])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["dev", "validation", "holdout", "all"])
    parser.add_argument("--folder", type=Path, default=FOLDER)
    args = parser.parse_args()
    split = args.split
    counts = Counter()
    errors = []
    if split == "all":
        inventory = json.loads(Path("datasets/inventory.json").read_text())
        item, = [d for d in inventory["dictionaries"] if d["id"] == "com.apple.dictionary.NOAD"]
        body, = Path("/System/Library/AssetsV2").glob(
            "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
        with body.open("rb") as stream:
            for xml in records(stream):
                check(ET.fromstring(xml), None, counts, errors)
    else:
        data = json.loads((args.folder / (split + ".json")).read_text())
        if data["meta"]["bundle"] != "com.apple.dictionary.NOAD" or data["meta"]["version"] != "2.6":
            raise ValueError("Expected NOAD 2.6")
        for row in data["entries"]:
            check(ET.fromstring(row["xml"]), row["raw"] or "", counts, errors)
    (args.folder / ("respelling_" + split + ".json")).write_text(json.dumps(
        dict(counts=counts, errors=errors), ensure_ascii=False))
    print(split, counts, errors[:3])


if __name__ == "__main__":
    main()
