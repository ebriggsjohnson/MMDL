"""Inspect field ownership on locally saved South Asian development lookups."""
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from dictionary_senses import linked_sense
from dictionary_sources import SOURCES
from structured import extract
from structured_lookup import Index, compact, key, NS
from tools.language_lists import FOLDER
from tools.universal_audit import OUT


def check_subentries(root, bundle, article, stats):
    """Suppress compounds and derivatives, then compare main fields."""
    blocks = [node for node in root.iter()
              if node.get("class", "").split()[:1] in (["cb"], ["drvb"])]
    if not blocks:
        return []
    stats["with_subentries"] += 1
    for block in blocks:
        block.set("hidden", "true")
    without_blocks = extract(root, bundle)
    changed = []
    for part in ("definitions", "examples", "example_translation", "pos", "pronunciation", "origin"):
        if article.values(part) != without_blocks.values(part):
            stats["leaked_" + part] += 1
            changed.append(part)
    return changed


def inspect_links(index, root, side):
    """Inspect possible local targets without following unverified redirects."""
    details = []
    for link in root.iter("a"):
        title = key(link.get("title", ""))
        fields = link.get("href", "").split(":")
        if len(fields) != 4 or fields[:2] != ["x-dictionary", "r"]:
            continue
        target, _, pointer = fields[3].partition("#")
        info = dict(title=title, bundle=target, pointer=pointer)
        details.append(info)
        candidates = set(index.titles.get(title, [])) | set(index.aliases.get(title, []))
        hits = [node for node in index.read(candidates, side)
                if node.get("id") == fields[2] and node.get("id") != root.get("id")]
        if len(hits) != 1:
            continue
        node = hits[0]
        info["target_title"] = node.get(NS + "title")
        info["definitions"] = extract(node, index.bundle).values("definitions")[:2]
        if pointer and target == index.bundle:
            child = linked_sense(node, pointer, index.bundle, side)
            if child is not None:
                info["scope"] = child.get("class")
                info["scope_defs"] = extract(child, index.bundle).values("definitions")[:2]
    return details


def main():
    out = OUT / "south_asia"
    out.mkdir(exist_ok=True, parents=True)
    inventory = json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
    for code in "pa hi bn ta mr gu kn ml or te ur sa as ne".split():
        index = None
        for source, side in [("frequency_" + code, code + "-en"), ("pairs_en_" + code, "en-" + code)]:
            path = FOLDER / (source + ".jsonl")
            if not path.exists():
                continue
            partial = []
            samples = {}
            stats = Counter()
            for row in map(json.loads, path.read_text().splitlines()):
                bundle, _, sides = SOURCES[row["dict_name"]]
                if not row["raw"] or side not in sides:
                    continue
                if not index or bundle != index.bundle:
                    item, = [i for i in inventory if i["id"] == bundle]
                    body, = Path("/System/Library/AssetsV2").glob(
                        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
                    index = Index(body, bundle)
                root, status = index.resolve(row["query"], side, row["raw"])
                if root is None:
                    stats[status] += 1
                    continue
                article = extract(root, bundle)
                if article.issues or compact(article.visible()) != compact(row["raw"]):
                    stats["unaligned"] += 1
                    continue
                stats["aligned"] += 1
                if not article.values("definitions"):
                    links = inspect_links(index, root, side)
                    if len(links) == 1 and links[0].get("scope_defs"):
                        stats["single_sense_targets"] += 1
                    text, kind = index.lookup(row["query"], side, row["raw"], {"definitions"})
                    if text:
                        stats[kind] += 1
                    else:
                        stats["partial"] += 1
                        partial.append(dict(links=links,
                                            word=row["query"], raw=row["raw"],
                                            xml=ET.tostring(root, encoding="unicode")))
                for key in check_subentries(root, bundle, article, stats):
                    samples.setdefault(key, row["word"])
            report = dict(stats=stats, samples=samples, partial=partial)
            (out / (side + ".json")).write_text(json.dumps(report, ensure_ascii=False, indent=2))
            print(side, stats, flush=True)


if __name__ == "__main__":
    main()
