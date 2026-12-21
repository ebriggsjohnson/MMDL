"""Trace unexpected saved lookup text to complete local XML records."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.alternate_keys import PONS, PUNJABI, WISDOM, alternate_keys, secondary_keys
from tools.body import NS, records
from tools.directions import OUT, route
from tools.evaluate import compact
from tools.probe_directions import visible
from tools.wisdom import FOLDER, compare, display
from tools.index import session


def cases(bundle):
    if bundle != WISDOM:
        for r in json.loads((OUT / (bundle + ".ambiguity.json")).read_text()):
            if r["status"] == "different":
                yield dict(word=r["word"], raw=r["raw"], candidates=r["ids"], direction=r["direction"])
        return
    review = json.loads((FOLDER / "index_checks.json").read_text())["review"]
    failed = {(r["word"], r["intended"]) for r in review if len(r["matches"]) != 1}
    for r in json.loads((FOLDER / "optional.json").read_text()):
        if (r["word"], r["title"]) in failed:
            yield dict(word=r["word"], raw=r["raw"], intended=r["title"], direction=r["direction"])
    for split in ("dev", "validation"):
        for r in json.loads((FOLDER / (split + ".json")).read_text())["entries"]:
            if compare(ET.fromstring(r["xml"]), r["raw"]) == "different":
                yield dict(word=r["word"], raw=r["raw"], split=split,
                           direction=route(bundle, ET.fromstring(r["xml"]).get("id", "")))


def trace(bundle, rows, stream):
    targets = defaultdict(list)
    for row in rows:
        row["matches"] = []
        if compact(row["raw"] or ""):
            targets[compact(row["raw"])].append(row)
    for n, xml in enumerate(stream):
        root = ET.fromstring(xml)
        texts = {compact(visible(root))}
        if bundle == WISDOM and b'hgSub1' in xml:
            texts.add(compact(display(root, [])))
        for text in texts.intersection(targets):
            for row in targets[text]:
                word = row["word"]
                kind = alternate_keys(bundle, root).get(word)
                if not kind:
                    kind = secondary_keys(bundle, root).get(word)
                ident = root.get("id", "")
                row["matches"].append(dict(id=ident, ordinal=n, title=root.get(NS+"title"),
                                           direction=route(bundle, ident), kind=kind))
    return rows


def main():
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    for item in inventory["dictionaries"]:
        bundle = item["id"]
        if bundle not in (PONS, PUNJABI, WISDOM):
            continue
        body, = Path("/System/Library/AssetsV2").glob(
            "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
        with body.open("rb") as source:
            rows = trace(bundle, list(cases(bundle)), records(source))
        target = FOLDER / "index.sqlite" if bundle == WISDOM else OUT / (bundle + ".sqlite")
        with session(body, target, bundle, item["version"]) as index:
            for row in rows:
                for field, extra in (("default", False), ("expanded", True)):
                    hits = index.directional(row["word"], row["direction"], include_secondary=extra)
                    row[field] = [root.get("id") for _, root in hits]
                if row["expanded"][:len(row["default"])] != row["default"]:
                    raise ValueError("Default candidates changed")
                row["recovered"] = (len(row["matches"]) == 1 and
                                    row["matches"][0]["id"] in row["expanded"])
        print("Recovered", sum(r["recovered"] for r in rows), "of", len(rows))
        (OUT / (bundle + ".trace.json")).write_text(json.dumps(rows, ensure_ascii=False, indent=2))
        print(bundle, Counter(len(r["matches"]) for r in rows),
              Counter(m["kind"] for r in rows for m in r["matches"]), flush=True)


if __name__ == "__main__":
    main()
