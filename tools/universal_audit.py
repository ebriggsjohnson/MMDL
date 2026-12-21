"""Resumable full-corpus structural audit for shared dictionary fields."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from structured import extract, PARTS
from dictionary_sources import supports
from tools.body import records

OUT = Path("datasets/universal")


def scan(item):
    path = OUT / (item["id"] + ".json")
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    identity = [item["version"], sha256(body.read_bytes()).hexdigest(),
                sha256(Path("structured.py").read_bytes()).hexdigest()]
    if path.exists() and json.loads(path.read_text())["identity"] == identity:
        return path.name
    counts = Counter()
    fields = Counter()
    examples = {}
    with body.open("rb") as stream:
        for i, xml in enumerate(records(stream), 1):
            root = ET.fromstring(xml)
            entry = extract(root, item["id"])
            if "".join(t for _, t in entry.ledger) != "".join(root.itertext()):
                raise ValueError((item["id"], i))
            counts["records"] += 1
            parts = {f.part for f in entry.fragments if f.text.strip() and not f.incomplete}
            fields.update(parts)
            if entry.issues:
                counts["deferred"] += 1
            elif parts.intersection({"definitions", "synonyms"}):
                counts["meaning"] += 1
            else:
                counts["partial"] += 1
                if len(examples) < 8:
                    examples.setdefault(",".join(sorted(parts)), i)
    if counts["records"] != item["bodies"][0]["records"]:
        raise ValueError(item["id"])
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(identity=identity, counts=counts, fields=fields,
                                    examples=examples), indent=2))
    temp.replace(path)
    print(path.name, counts, flush=True)
    return path.name


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    items = [i for i in json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
             if len(i["bodies"]) == 1]
    items.sort(key=lambda i: -i["bodies"][0]["records"])
    with ProcessPoolExecutor(args.workers) as pool:
        reports = [json.loads((OUT / f).read_text()) for f in pool.map(scan, items)]
    for item, report in zip(items, reports):
        expected = {k for k in PARTS if supports(item["id"], k)}
        difference = set(report["fields"]) ^ expected
        if difference:
            print("Field menu mismatch", item["id"], sorted(difference))
    for key in ("counts", "fields"):
        print(key, sum((Counter(r[key]) for r in reports), Counter()))


if __name__ == "__main__":
    main()
