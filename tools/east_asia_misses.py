"""Trace coverage gaps in saved frequency lookups for Thai, Korean and Cantonese."""
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from dictionary_sources import SOURCES, route
from structured import extract
from structured_lookup import Index, compact
from tools.east_asia_review import DEST, FOLDER
from tools.universal_replay import direction

CASES = ("frequency_th", "pairs_th_th", "frequency_ko", "pairs_ko_ko", "frequency_yue")


def audit():
    items = json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
    DEST.mkdir(exist_ok=True, parents=True)
    summary = {}
    for case in CASES:
        rows = list(map(json.loads, (FOLDER / (case + ".jsonl")).read_text().splitlines()))
        bundle, version, sides = SOURCES[rows[0]["dict_name"]]
        side = direction(case.split("_")[1], sides)
        item, = [i for i in items if i["id"] == bundle]
        assert version == item["version"]
        body, = Path("/System/Library/AssetsV2").glob(
            "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
        index = Index(body, bundle)
        counts, details = Counter(), Counter()
        title_prefix = {}
        for title in index.titles:
            if title:
                title_prefix.setdefault(title[0], []).append(title)
        records = []
        for row in rows:
            query, raw = row["query"], row["raw"]
            root, status = index.resolve(query, side, raw)
            if root is None:
                if not raw:
                    result = "neither"
                elif side and all(c.isascii() for c in query):
                    result = "latin"
                else:
                    result = "live_only"
            else:
                article = extract(root, bundle)
                if article.issues:
                    result = "deferred"
                elif article.values("definitions"):
                    result = "definitions"
                elif index.lookup(query, side, raw, {"definitions"})[1] == "redirect":
                    result = "redirect"
                else:
                    result = "no_definition"
            candidates = []
            if result in ("live_only", "latin"):
                prefix = raw.replace("-", "").replace("ː", "") if case == "pairs_ko_ko" else raw
                for title in title_prefix.get(raw[0], []):
                    if compact(prefix).startswith(compact(title)):
                        for target in index.read(index.titles[title], "" if result == "latin" else side):
                            if compact(extract(target, bundle).visible()) == compact(raw):
                                candidates.append(ET.tostring(target, encoding="unicode"))
            if len(candidates) == 1:
                target = ET.fromstring(candidates[0])
                if side and route(bundle, target.get("id", "")) != side:
                    details["opposite_direction"] += 1
                else:
                    details["different_title"] += 1
            if root is not None and "bound form / character" in article.values("pos"):
                details["bound_form_" + result] += 1
            if status in ("derivative", "variant"):
                details[status] += 1
            counts[result] += 1
            records.append(dict(query=query, raw=raw, candidates=candidates, result=result, status=status,
                                xml=ET.tostring(root, encoding="unicode") if result == "no_definition" or status in ("derivative", "variant") else ""))
        (DEST / (case + "_misses.json")).write_text(json.dumps(records, ensure_ascii=False, indent=2))
        summary[case] = dict(outcomes=counts, details=details)
        print(case, counts, details)
    (DEST / "misses_summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    audit()
