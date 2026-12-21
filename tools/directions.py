"""Audit direction-specific exact headwords in installed bilingual bundles."""
import html
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.body import NS, records
from dictionary_sources import PAIRS, route

OUT = Path("datasets/step5/directions")


def scan(item, body):
    counts = Counter()
    titles = defaultdict(Counter)
    languages = defaultdict(Counter)
    with body.open("rb") as stream:
        for xml in records(stream):
            header = xml.split(b">", 1)[0]
            attrs = dict(re.findall(rb' (id|d:title|lang)="([^"]*)"', header))
            direction = route(item["id"], attrs.get(b"id", b"").decode())
            title = html.unescape(attrs.get(b"d:title", b"").decode())
            counts[direction] += 1
            languages[direction][attrs.get(b"lang", b"").decode()] += 1
            if title:
                titles[direction][title] += 1
    if sum(counts.values()) != item["bodies"][0]["records"]:
        raise ValueError("Refresh inventory")
    sets = [set(t) for d, t in titles.items() if d != "unknown"]
    shared = set.intersection(*sets) if len(sets) == 2 else set()
    rng = random.Random(674)
    samples = {}
    for direction, words in titles.items():
        unique = sorted(w for w, n in words.items() if n == 1 and w not in shared)
        samples[direction] = rng.sample(unique, min(12, len(unique)))
    overlaps = sorted(w for w in shared if len(w) >= 3 and w.isalpha())
    samples["shared"] = rng.sample(overlaps, min(12, len(overlaps)))
    targets = {w for values in samples.values() for w in values}
    examples = defaultdict(list)
    with body.open("rb") as stream:
        for xml in records(stream):
            m = re.search(rb' d:title="([^"]*)"', xml.split(b">", 1)[0])
            if m and html.unescape(m[1].decode()) in targets:
                root = ET.fromstring(xml)
                word = root.get(NS + "title")
                examples[word].append(dict(direction=route(item["id"], root.get("id", "")),
                                           xml=xml.decode()))
    return dict(bundle=item["id"], name=item["bundle"], version=item["version"], counts=counts,
                root_languages=languages, distinct={k: len(t) for k, t in titles.items()},
                shared=len(shared), samples=samples, examples=examples)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    summary = []
    for item in inventory["dictionaries"]:
        if len(item["languages"]) != 2:
            continue
        body, = Path("/System/Library/AssetsV2").glob(
            "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
        row = scan(item, body)
        (OUT / (item["id"] + ".json")).write_text(json.dumps(row, ensure_ascii=False))
        summary.append({k: v for k, v in row.items() if k not in ("samples", "examples")})
        print(row["name"], row["counts"], row["shared"], flush=True)
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
