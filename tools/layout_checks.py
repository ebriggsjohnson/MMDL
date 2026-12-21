"""Compare one example of every top-level layout with local DictionaryServices."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.body import NS, records
from tools.census import OUT
from tools.evaluate import compact
from tools.probe_directions import visible

DEST = Path("datasets/step5/layouts")


def classify(root, raw):
    if not root.get(NS + "title"):
        return "untitled"
    if not raw or not raw.strip():
        return "miss"
    if any(n.tag.rsplit("}", 1)[-1] == "img" for n in root.iter()):
        return "image_review"
    if compact(visible(root)) == compact(raw):
        return "aligned"
    return "different"


def main():
    from dict_lookup import MacOSDictionary
    backend = MacOSDictionary()
    sources = backend.list_dictionary_details()
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    databases = json.loads((OUT / "summary.json").read_text())["databases"]
    DEST.mkdir(exist_ok=True, parents=True)
    totals = Counter()
    summary = {}
    for item in inventory["dictionaries"]:
        key = item["id"] + "/Body.data"
        if key not in databases:
            continue
        report = json.loads((OUT / databases[key]["file"]).read_text())
        path = DEST / (item["id"] + ".json")
        source, = [d for d in sources if Path(d["path"]).name == item["bundle"]]
        body = Path(source["path"]) / "Contents/Resources/Body.data"
        digest = hashlib.sha256(body.read_bytes()).hexdigest()
        if digest != report["identity"][-1]:
            raise ValueError("Rerun census after update")
        examples = {n: shape for shape, n in report["examples"]["layouts"].items()
                    if shape.startswith("entry>")}
        cached = json.loads(path.read_text()) if path.exists() else {}
        if cached.get("digest") == digest and len(cached["rows"]) == len(examples):
            rows = cached["rows"]
        else:
            backend.select_dictionary(source["name"])
            rows = []
            with body.open("rb") as stream:
                for ordinal, xml in enumerate(records(stream), 1):
                    if ordinal not in examples:
                        continue
                    root = ET.fromstring(xml)
                    title = root.get(NS + "title")
                    raw = backend.lookup(title) if title else None
                    rows.append(dict(shape=examples[ordinal], ordinal=ordinal, word=title,
                                     raw=raw, xml=xml.decode(), status=classify(root, raw)))
                    if len(rows) == len(examples):
                        break
            if len(rows) != len(examples):
                raise ValueError("Missing layout example")
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(digest=digest, rows=rows), ensure_ascii=False))
            tmp.replace(path)
        summary[item["id"]] = Counter(r["status"] for r in rows)
        totals.update(summary[item["id"]])
        print(len(summary), item["id"], summary[item["id"]], flush=True)
    (DEST / "summary.json").write_text(json.dumps(dict(totals=totals, sources=summary), indent=2))
    print(totals)


if __name__ == "__main__":
    main()
