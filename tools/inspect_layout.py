"""Show a local example of a common or rare layout, optionally with live lookup text."""
import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.body import NS, records
from tools.census import OUT


def select(report, role, rare):
    counts = report["counts"]["layouts"]
    candidates = [shape for shape in counts if shape.startswith(role + ">")]
    if not candidates:
        raise ValueError(f"No layouts found for {role}")
    shape = (min if rare else max)(candidates, key=counts.get)
    return shape, counts[shape], report["examples"]["layouts"][shape]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", help="Exact bundle identifier from inventory.json")
    parser.add_argument("--role", default="entry")
    parser.add_argument("--rare", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    item = next((d for d in inventory["dictionaries"] if d["id"] == args.bundle), None)
    key = args.bundle + "/Body.data"
    summary = json.loads((OUT / "summary.json").read_text())
    if not item or key not in summary["databases"]:
        parser.error("No completed single-database report for that identifier")
    report = json.loads((OUT / summary["databases"][key]["file"]).read_text())
    shape, count, ordinal = select(report, args.role, args.rare)
    root = Path("/System/Library/AssetsV2")
    path, = root.glob("*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    if hashlib.sha256(path.read_bytes()).hexdigest() != report["identity"][-1]:
        parser.error("Database changed. Rerun inventory and census.")
    with path.open("rb") as stream:
        xml = next(x for i, x in enumerate(records(stream), 1) if i == ordinal)
    entry = ET.fromstring(xml)
    title = entry.get(NS + "title")
    print(shape, "occurrences", count, "record", ordinal, "title", title)
    if args.live and title:
        from dict_lookup import MacOSDictionary
        db = MacOSDictionary()
        names = [d["name"] for d in db.list_dictionary_details()
                 if Path(d["path"]).name == item["bundle"]]
        if len(names) != 1:
            parser.error("Cannot identify one installed source")
        db.select_dictionary(names[0])
        print("Lookup", db.lookup(title))
    print(xml.decode())


if __name__ == "__main__":
    main()
