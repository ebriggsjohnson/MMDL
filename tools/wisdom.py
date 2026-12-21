"""WISDOM 1.1 display comparison and optional spelling probes."""
import argparse
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.body import NS, records
from tools.directions import route
from tools.evaluate import compact
from tools.probe_directions import visible

BUNDLE = "com.apple.dictionary.ja-en.WISDOM"
FOLDER = Path("datasets/step5/wisdom")


def display(node, omitted):
    if node.get("hidden") in ("true", "1", "hidden"):
        return ""
    if node.get(NS + "priority") == "2" and "hgSub1" in node.get("class", "").split():
        omitted.append(visible(node))
        return ""
    return (node.text or "") + "".join(display(c, omitted) + (c.tail or "") for c in node)


def compare(root, raw):
    if not raw or not raw.strip():
        return "miss"
    if compact(visible(root)) == compact(raw):
        return "full"
    omitted = []
    text = display(root, omitted)
    if omitted and compact(text) == compact(raw):
        return "priority"
    return "different"


def local_dictionary():
    from dict_lookup import MacOSDictionary
    db = MacOSDictionary()
    item, = [d for d in json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
             if d["id"] == BUNDLE]
    source, = [d for d in db.list_dictionary_details()
               if d.get("path") and Path(d["path"]).name == item["bundle"]]
    db.select_dictionary(source["name"])
    return db, source


def validate():
    from tools.alternate_keys import alternate_keys
    db, _ = local_dictionary()
    data = json.loads((FOLDER / "validation.json").read_text())
    if data["meta"]["bundle"] != BUNDLE or data["meta"]["version"] != "1.1":
        raise ValueError("Expected WISDOM 1.1")
    rows = []
    for row in data["entries"]:
        root = ET.fromstring(row["xml"])
        status = compare(root, row["raw"])
        probes = []
        if status == "miss":
            for word in alternate_keys(BUNDLE, root):
                raw = db.lookup(word)
                probes.append(dict(word=word, raw=raw, status=compare(root, raw)))
        rows.append(dict(word=row["word"], status=status, probes=probes))
    (FOLDER / "validation_checks.json").write_text(json.dumps(rows, ensure_ascii=False))
    print("Validation", Counter(r["status"] for r in rows))
    print("Alternate probes", Counter(p["status"] for r in rows for p in r["probes"]))


def probe():
    from tools.alternate_keys import alternate_keys
    db, source = local_dictionary()
    # Exclude reserved sample titles before probing optional spellings.
    reserved = {r["word"] for split in ("validation", "holdout")
                for r in json.loads((FOLDER / (split + ".json")).read_text())["entries"]}
    rows = []
    with (Path(source["path"]) / "Contents/Resources/Body.data").open("rb") as stream:
        for xml in records(stream):
            if b"(" not in xml.split(b">", 1)[0]:
                continue
            root = ET.fromstring(xml)
            title = root.get(NS + "title", "")
            if title in reserved:
                continue
            for word, kind in alternate_keys(BUNDLE, root).items():
                if word in reserved:
                    continue
                raw = db.lookup(word)
                rows.append(dict(title=title, word=word, kind=kind, raw=raw,
                                 direction=route(BUNDLE, root.get("id", "")),
                                 status=compare(root, raw)))
    (FOLDER / "optional.json").write_text(json.dumps(rows, ensure_ascii=False))
    print(Counter((r["direction"], r["kind"], r["status"]) for r in rows))


def verify_index():
    from tools.index import build, session
    item, = [d for d in json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
             if d["id"] == BUNDLE]
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    params = body, FOLDER / "index.sqlite", BUNDLE, item["version"]
    build(*params)
    counts = Counter()
    review = []
    with session(*params) as index:
        for row in json.loads((FOLDER / "optional.json").read_text()):
            hits = index.directional(row["word"], row["direction"])
            titles = [root.get(NS + "title") for _, root in hits]
            if not hits or (hits[0][0] != "exact" and row["title"] not in titles):
                raise ValueError("Missing WISDOM candidate")
            status = "exact" if hits[0][0] == "exact" else "alternate"
            if len(hits) > 1:
                status += "_multiple"
            counts[status] += 1
            aligned = [root.get("id") for _, root in hits
                       if compare(root, row["raw"]) in ("full", "priority")]
            if len(aligned) == 1:
                counts["single_visible_match"] += 1
            if row["status"] == "different" or len(aligned) != 1:
                review.append(dict(word=row["word"], intended=row["title"],
                                   titles=titles, matches=aligned))
    (FOLDER / "index_checks.json").write_text(json.dumps(
        dict(counts=counts, review=review), ensure_ascii=False, indent=2))
    print(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--index", action="store_true")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    data = json.loads((FOLDER / "dev.json").read_text())
    if data["meta"]["bundle"] != BUNDLE or data["meta"]["version"] != "1.1":
        raise ValueError("Expected WISDOM 1.1")
    rows = []
    for row in data["entries"]:
        root = ET.fromstring(row["xml"])
        omitted = []
        display(root, omitted)
        rows.append(dict(word=row["word"], status=compare(root, row["raw"]), secondary=omitted))
    (FOLDER / "comparison.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print(Counter(r["status"] for r in rows))
    if args.live:
        probe()
    if args.index:
        verify_index()
    if args.validate:
        validate()


if __name__ == "__main__":
    main()
