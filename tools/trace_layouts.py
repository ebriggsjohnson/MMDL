"""Look for positive evidence of another matching record, without selecting a sense."""
from collections import Counter
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from tools.body import NS, records
from tools.evaluate import compact
from tools.layout_checks import DEST
from tools.noad import audit, visible as noad_visible
from tools.probe_directions import visible
from tools.wisdom import BUNDLE, display


def projections(bundle, root):
    yield "visible", compact(visible(root))
    if bundle == "com.apple.dictionary.zh_TW.wn":
        for node in root:
            if (node.get("hidden") == "true" and
                    {"subEntryBlock", "t_compounds"} <= set(node.get("class", "").split())):
                node.attrib.pop("hidden")
                try:
                    expanded = compact(visible(root))
                finally:
                    node.set("hidden", "true")
                yield "compound_links", expanded
    if bundle == BUNDLE:
        yield "secondary_header", compact(display(root, []))
    if bundle == "com.apple.dictionary.NOAD":
        yield "without_ipa", compact(noad_visible(audit(root)))


def main():
    counts = Counter()
    results = []
    for item in json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]:
        bundle = item["id"]
        path = DEST / (bundle + ".json")
        if not path.exists():
            continue
        rows = [r for r in json.loads(path.read_text())["rows"] if r["status"] == "different"]
        if not rows:
            continue
        titles = {r["word"].casefold() for r in rows}
        targets = {compact(r["raw"]) for r in rows}
        titles.update(r["raw"].split()[0].casefold() for r in rows)
        matches = {}
        body, = Path("/System/Library/AssetsV2").glob(
            "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
        with body.open("rb") as stream:
            for n, xml in enumerate(records(stream), 1):
                # Include early alphabet entries and all matching case-folded titles.
                # This is a bounded search, so a miss remains unresolved.
                if n > 250:
                    title = re.search(rb'd:title="([^"]+)"', xml.split(b">", 1)[0])
                    if not title or title[1].decode().casefold() not in titles:
                        continue
                root = ET.fromstring(xml)
                for kind, text in projections(bundle, root):
                    if text in targets:
                        matches.setdefault(text, []).append(
                            dict(ordinal=n, title=root.get(NS+"title"), kind=kind))
                        break
        for row in rows:
            hits = matches.get(compact(row["raw"]), [])
            if len(hits) != 1:
                reason = "multiple" if hits else "unresolved"
            elif hits[0]["ordinal"] == row["ordinal"]:
                reason = hits[0]["kind"]
            elif hits[0]["title"] == row["word"]:
                reason = "same_title"
            else:
                reason = "different_title"
            counts[reason] += 1
            results.append(dict(bundle=bundle, word=row["word"], ordinal=row["ordinal"],
                                reason=reason, hits=hits))
    (DEST / "traces.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print(counts)


if __name__ == "__main__":
    main()
