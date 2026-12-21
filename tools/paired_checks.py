"""Check bilingual source and target anchors together against raw validation captures."""
import json
from xml.etree import ElementTree as ET

from tools.bilingual import FOLDER, audit
from tools.evaluate import compact
from tools.probe_directions import visible
from tools.sense_checks import check, meanings


def check_pairs(expected, report):
    labels = [(pos, meaning, [s for s, _ in pairs]) for pos, meaning, pairs in expected]
    errors = check(labels, meanings(report, True))
    anchors = [pair for _, _, pairs in expected for pair in pairs]
    if len(report["examples"]) != len(anchors):
        errors.append("pair count")
    for i, (pair, actual) in enumerate(zip(anchors, report["examples"]), 1):
        for key, target in zip(("source", "target"), pair):
            if not any(compact(target) in compact(t) for t in actual[key]):
                errors.append(f"pair {i} {key}")
    return errors


def main():
    data = json.loads((FOLDER / "validation.json").read_text())["entries"]
    anchors = json.loads((FOLDER / "validation_anchors.json").read_text())
    results = {}
    for word, labels in anchors.items():
        row, = [r for r in data if r["word"] == word]
        root = ET.fromstring(row["xml"])
        report = audit(root)
        if report["issues"] or compact(visible(root)) != compact(row["raw"] or ""):
            results[word] = ["deferred"]
        else:
            results[word] = check_pairs(labels, report)
    (FOLDER / "validation_pair_checks.json").write_text(json.dumps(results, ensure_ascii=False))
    print(len(results), "entries", sum(map(len, anchors.values())), "senses",
          sum(len(p) for rows in anchors.values() for _, _, p in rows), "pairs",
          {k: v for k, v in results.items() if v})


if __name__ == "__main__":
    main()
