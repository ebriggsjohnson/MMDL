"""Test shared field extraction against independently reviewed local captures."""
from collections import defaultdict, Counter
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from structured import extract
from dictionary_sources import route
from tools.universal_audit import OUT
from tools.evaluate import compact

ROOT = Path("datasets/step5")


def pairs(entry):
    result = defaultdict(lambda: [[], []])
    for f in entry.fragments:
        if f.example and f.part in ("examples", "example_translation"):
            result[(f.scope, f.example)][f.part == "example_translation"].append(f.text.strip())
    return [(scope, [" ".join(s), " ".join(t)]) for (scope, _), (s, t) in result.items()]


def senses(entry):
    return [scope for scope, kind in entry.groups.items() if kind == "semb"]


def reviewed(kind, entry, side):
    if kind == "bilingual":
        ordered = senses(entry)
        examples = pairs(entry)
        return dict(direction=side,
                    reading=entry.values("pronunciation" if side=="zh-en" else "reading"),
                    translation=entry.values("definitions"), pos=entry.values("pos"),
                    examples=[p for _, p in examples],
                    example_senses=[ordered.index(scope)+1 if scope in ordered else None
                                    for scope, _ in examples])
    keys = {"pos":"pos","definition":"definitions","example":"examples",
            "reference_definition":"references","register":"labels",
            "inflection_label":"labels","inflection":"inflections"}
    return {k:[v.rstrip(".") for v in entry.values(part)] for k, part in keys.items()}


def validate(labels, entry):
    groups = senses(entry)
    if len(groups) != len(labels):
        return ["sense count"]
    errors = []
    for scope, (pos, meaning, expected) in zip(groups, labels):
        if pos not in [f.text.strip() for f in entry.fragments
                       if f.part == "pos" and scope[:len(f.scope)] == f.scope]:
            errors.append("pos")
        if not any(compact(meaning) in compact(f.text) for f in entry.fragments
                   if f.part == "definitions" and f.scope == scope):
            errors.append("meaning")
        actual = [p for owner, p in pairs(entry) if owner == scope]
        if len(expected) != len(actual) or any(compact(a) not in compact(b)
                for x, y in zip(expected, actual) for a, b in zip(x, y)):
            errors.append("pairs")
    return errors


def main():
    output = {}
    for kind, split, file in [("english","dev","reviewed"), ("bilingual","dev","reviewed"),
                              ("bilingual","validation","validation_anchors")]:
        directory = ROOT / kind
        data = json.loads((directory / (split+".json")).read_text())
        labels = json.loads((directory / (file+".json")).read_text())
        results = {}
        for row in data["entries"]:
            word = row["word"]
            if word not in labels:
                continue
            root = ET.fromstring(row["xml"])
            bundle = data["meta"]["bundle"]
            entry = extract(root, bundle)
            if entry.issues or compact(entry.visible()) != compact(row["raw"] or ""):
                results[word] = ["deferred"]
            elif split == "validation":
                results[word] = validate(labels[word], entry)
            else:
                actual = reviewed(kind, entry, route(bundle, root.get("id", "")))
                results[word] = [k for k,v in labels[word].items() if actual[k] != v]
        assert set(labels) == set(results)
        output[kind+"_"+split] = results
        print(kind, split, len(results), {k:v for k,v in results.items() if v})
    (OUT / "checks.json").write_text(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
