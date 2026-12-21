"""Stream XML structure counts. Restart the same command to reuse completed databases."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.body import records, NS

OUT = Path("datasets/analysis")
SCHEMA = 1


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
    tmp.replace(path)


def scan(stream):
    totals = defaultdict(Counter)
    examples = defaultdict(dict)
    errors = []
    count = 0
    for count, xml in enumerate(records(stream), 1):
        try:
            root = ET.fromstring(xml)
        except ET.ParseError as exc:
            errors.append([count, str(exc)])
            continue
        stack = [(root, "", False)]
        seen = set()
        while stack:
            node, prefix, hidden = stack.pop()
            tag = node.tag.removeprefix(NS)
            classes = node.get("class", "").split()
            role = classes[0] if classes else tag
            path = prefix + "/" + role
            hidden = hidden or node.get("hidden") in ("true", "1", "hidden")
            totals["tags"][tag] += 1
            totals["attributes"].update(node.keys())
            totals["classes"].update(classes)
            seen.update(classes)
            totals["paths"][path] += 1
            examples["paths"].setdefault(path, count)
            if hidden:
                totals["hidden"][role] += 1
            if role in ("se1", "se2", "msDict", "sg", "sense", "entry"):
                children = [c.get("class", "").split()[0] if c.get("class", "").strip()
                            else c.tag.removeprefix(NS) for c in node]
                # Collapse adjacent repeats so long lists share a layout.
                shape = role + ">" + "/".join(v for i, v in enumerate(children)
                                               if not i or children[i-1] != v)
                totals["layouts"][shape] += 1
                examples["layouts"].setdefault(shape, count)
            for child in node:
                stack.append((child, path, hidden))
        totals["entries_with_class"].update(seen)
    return dict(records=count, errors=errors, counts=totals, examples=examples)


def process(path, key, expected, version, out):
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    identity = [SCHEMA, key, version, fingerprint]
    target = out / (hashlib.sha256(key.encode()).hexdigest()[:24] + ".json")
    result = None
    if target.exists():
        cached = json.loads(target.read_text(encoding="utf8"))
        if cached["identity"] == identity:
            result = cached
    if result is None:
        with path.open("rb") as stream:
            result = scan(stream)
        result["identity"] = identity
        save(target, result)
    if result["records"] != expected:
        raise ValueError(f"Inventory mismatch: expected {expected}, read {result['records']}")
    return dict(file=target.name, records=expected, errors=len(result["errors"]),
                layouts=len(result["counts"].get("layouts", {})))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    assets = {}
    for path in Path("/System/Library/AssetsV2").glob("*DictionaryServices*/*/AssetData/*.dictionary"):
        if path.name in assets:
            raise ValueError(f"Duplicate bundle {path.name}")
        assets[path.name] = path
    jobs = []
    for item in inventory["dictionaries"]:
        for body in item["bodies"]:
            key = item["id"] + "/" + body["file"]
            path = assets[item["bundle"]] / "Contents/Resources" / body["file"]
            jobs.append((path, key, body["records"], item["version"], OUT))
    done, failed = {}, {}
    with ProcessPoolExecutor(args.workers) as pool:
        futures = {pool.submit(process, *job): job[1] for job in jobs}
        for future in as_completed(futures):
            key = futures[future]
            try:
                done[key] = future.result()
            except Exception as exc:
                failed[key] = str(exc)
            summary = dict(expected=len(jobs), completed=len(done),
                           records=sum(d["records"] for d in done.values()),
                           errors=sum(d["errors"] for d in done.values()),
                           failed=failed, databases=done)
            save(OUT / "summary.json", summary)
            print(len(done), key, summary["records"], summary["errors"], flush=True)
    if failed or summary["records"] != inventory["summary"]["records"]:
        raise SystemExit("Incomplete inventory. Check summary.json")


if __name__ == "__main__":
    main()
