"""Capture random unique dictionary titles, source XML and DictionaryServices text."""
import argparse
import json
import plistlib
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

from dict_lookup import MacOSDictionary
from tools.body import records, NS


def sample(path, count, seed):
    # Keep only record offsets by ordinal until we know which titles are unique.
    titles = {}
    with path.open("rb") as file:
        for index, xml in enumerate(records(file)):
            title = re.search(rb'd:title="([^"]+)"', xml.split(b">", 1)[0])
            if title:
                key = title[1]
                titles[key] = None if key in titles else index
        indices = [i for i in titles.values() if i is not None]
        chosen = set(random.Random(seed).sample(indices, count))
        for index, xml in enumerate(records(file)):
            if index in chosen:
                yield ET.fromstring(xml).attrib[NS + "title"], xml.decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dict", default="现代汉语规范词典")
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    db = MacOSDictionary()
    matches = [d for d in db.list_dictionary_details() if d["name"] == args.dict]
    if len(matches) != 1 or args.count < 5:
        parser.error("Need one downloaded dictionary with this exact name and at least five records")
    path = Path(matches[0]["path"]) / "Contents"
    with (path / "Info.plist").open("rb") as file:
        info = plistlib.load(file)
    body = path / "Resources/Body.data"
    if not body.is_file():
        parser.error("Localized databases require locale matching. Use tools.inventory for their counts.")
    db.select_dictionary(args.dict)
    rows = [dict(word=w, xml=x, raw=db.lookup(w)) for w, x in
            sample(body, args.count, args.seed)]
    random.Random(args.seed).shuffle(rows)
    hits = sum(bool(row["raw"]) for row in rows)
    if not hits:
        parser.error("No successful lookups")
    args.out.mkdir(parents=True, exist_ok=False)
    meta = dict(bundle=info["CFBundleIdentifier"], dictionary=args.dict, seed=args.seed,
                version=info.get("CFBundleShortVersionString"),
                captured=datetime.now(timezone.utc).isoformat())
    a, b = len(rows)*3//5, len(rows)*4//5
    for split, group in zip(("dev", "validation", "holdout"), (rows[:a], rows[a:b], rows[b:])):
        (args.out / (split + ".json")).write_text(
            json.dumps(dict(meta=meta, entries=group), ensure_ascii=False, indent=2), encoding="utf8")
    print(f"{hits}/{len(rows)} lookups returned text")


if __name__ == "__main__":
    main()
