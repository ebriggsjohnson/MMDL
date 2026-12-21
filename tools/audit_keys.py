"""Build and check Punjabi and PONS alternate keys against local XML."""
import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.alternate_keys import PONS, PUNJABI
from tools.directions import OUT, route
from tools.index import build, session
from tools.probe_directions import compare


def audit(index):
    counts = Counter()
    examples = defaultdict(list)
    rng = random.Random(341)
    for word, kind, ident in index.db.execute("""
        SELECT word, kind, id FROM alternate JOIN records USING(n) ORDER BY n, word
    """):
        direction = route(index.bundle, ident)
        hits = index.directional(word, direction, include_secondary=kind == "variant")
        if not hits:
            raise ValueError("Missing alternate")
        counts[kind] += 1
        if hits[0][0] == "exact":
            counts["shadowed"] += 1
            continue
        if not any(k == kind and root.get("id") == ident for k, root in hits):
            raise ValueError("Wrong alternate target")
        if len(hits) > 1:
            counts["multiple"] += 1
            continue
        group = direction + "/" + kind
        counts[group] += 1
        # Uniform bounded sample of unambiguous keys per direction and class.
        slot = rng.randrange(counts[group]) if counts[group] > 25 else counts[group] - 1
        if slot < 25:
            row = dict(word=word, group=group, direction=direction,
                       xml=ET.tostring(hits[0][1], encoding="unicode"))
            if slot < len(examples[group]):
                examples[group][slot] = row
            else:
                examples[group].append(row)
    return dict(counts=counts, examples=[r for rows in examples.values() for r in rows])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    if args.live:
        from dict_lookup import MacOSDictionary
        db = MacOSDictionary()
        sources = db.list_dictionary_details()
    for item in inventory["dictionaries"]:
        bundle = item["id"]
        if bundle not in (PUNJABI, PONS):
            continue
        report = OUT / (bundle + ".keys.json")
        if args.live:
            name, = [d["name"] for d in sources
                     if d.get("path") and Path(d["path"]).name == item["bundle"]]
            db.select_dictionary(name)
            data = json.loads(report.read_text())
            counts = Counter()
            for row in data["examples"]:
                row["raw"] = db.lookup(row["word"])
                row["status"], _ = compare(row["raw"], [row])
                counts[row["group"] + "/" + row["status"]] += 1
            data["live"] = counts
            report = OUT / (bundle + ".live_keys.json")
        else:
            body, = Path("/System/Library/AssetsV2").glob(
                "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
            params = body, OUT / (bundle + ".sqlite"), bundle, item["version"]
            build(*params)
            with session(*params) as index:
                data = audit(index)
            counts = data["counts"]
        report.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        print(bundle, counts, flush=True)


if __name__ == "__main__":
    main()
