"""Compare independently labeled anchors with ordered Oxford sense groups."""
import json
from pathlib import Path

from tools.evaluate import compact

FOLDER = Path("datasets/step5")


def meanings(report, bilingual):
    """Keep each example under its closest meaning and inherit POS by ancestry."""
    sense_role = "semb" if bilingual else "msDict"
    groups = {tuple(g["scope"]): g["role"] for g in report["groups"]}
    senses = {scope: dict(pos=[], meanings=[], examples=[])
              for scope, role in groups.items() if role == sense_role}
    labels = {}
    for field in report["fields"]:
        key, text = field["field"], field["text"].strip()
        scope = tuple(field["scope"])
        if key == "pos":
            labels.setdefault(scope, []).append(text)
        while scope and scope not in senses:
            scope = scope[:-1]
        if not scope:
            continue
        if key in ("definition", "translation", "reference_definition"):
            senses[scope]["meanings"].append(text)
        if key in ("example", "construction"):
            senses[scope]["examples"].append(text)
    for scope, sense in senses.items():
        while scope and scope not in labels:
            scope = scope[:-1]
        sense["pos"] = labels.get(scope, [])
    return list(senses.values())


def check(expected, actual):
    errors = []
    if len(expected) != len(actual):
        errors.append("sense count")
    for i, ((pos, meaning, examples), sense) in enumerate(zip(expected, actual), 1):
        if sense["pos"] != [pos]:
            errors.append(f"{i} pos")
        if not any(compact(meaning) in compact(t) for t in sense["meanings"]):
            errors.append(f"{i} meaning")
        got = sense["examples"]
        if len(got) != len(examples) or any(compact(a) not in compact(b)
                                            for a, b in zip(examples, got)):
            errors.append(f"{i} examples")
    return errors


def main():
    labels = json.loads((FOLDER / "sense_checks.json").read_text())
    results = []
    for name, file in [("oxford", "noad.json"), ("bilingual", "bilingual/audit.json")]:
        rows = json.loads((FOLDER / file).read_text())["review"]
        for word, expected in labels[name].items():
            row, = [r for r in rows if r["word"] == word]
            actual = meanings(row, name == "bilingual")
            errors = check(expected, actual)
            if not row["aligned"] or row["issues"]:
                errors.append("deferred")
            results.append(dict(word=word, actual=actual, errors=errors))
    (FOLDER / "sense_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print(len(results), "checked", [(r["word"], r["errors"]) for r in results if r["errors"]])


if __name__ == "__main__":
    main()
