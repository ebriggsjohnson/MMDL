"""Offline Oxford English–Chinese field and translation direction audit."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.body import NS, records
from tools.evaluate import compact
from tools.directions import route as record_direction
from tools.xml_fields import collect

BUNDLE = "com.apple.dictionary.zh_CN-en.OCD"
FOLDER = Path("datasets/step5/bilingual")
GROUPS = {"gramb", "semb", "trg", "trgg", "exg", "pvg", "pvsec", "infg", "prx", "hvg", "frmg", "lg", "cn"}
FIELDS = {"box": "usage_note", "cnttl": "context_title", "cntxt": "context_note", "ef": "expansion",
          "pvv": "phrasal_variant", "hv": "variant", "frm": "form", "hw": "headword", "ps": "pos", "ind": "sense_hint", "fld": "subject",
          "reg": "register", "lev": "usage", "cnt": "countability", "inf": "inflection",
          "gr": "inflection_label", "gl": "gloss", "pgr": "pattern", "pv": "phrasal_verb",
          "xrg": "cross_reference", "co": "collocate", "cs": "subject_collocate"}


def direction(root):
    return record_direction(BUNDLE, root.get("id", ""))


def audit(root):
    route = direction(root)

    def classify(node, path, tokens, issues):
        role = path[-1]
        if role == "ph":
            if node.get("dialect"):
                return "pronunciation_" + node.get("dialect")
            return "reading" if route == "zh-en" else "pronunciation"
        if role == "gp" and "prx" in path and (node.text or "").strip() in ("BrE", "AmE"):
            return "dialect"
        if role == "gp" and len(path) > 1:
            if path[-2] == "prx" and (node.text or "").strip() == "/":
                return "punctuation"
            if path[-2] == "trg" and (node.text or "").strip() in ("and", "or"):
                return "connector"
        if "sn" in tokens:
            return "example_marker" if "exg" in path else "number"
        if "ty_label" in tokens:
            return "section_label"
        if role == "trans":
            if "trg" not in path:
                issues.add("translation outside target group")
            if "ty_pinyin" in tokens:
                return "example_reading" if "exg" in path else "target_reading"
            return "example_translation" if "exg" in path else "translation"
        if role in ("ex", "con"):
            if "exg" not in path:
                issues.add("example outside example group")
            return "example" if role == "ex" else "construction"
        return FIELDS.get(role)

    groups, fields, spans, issues = collect(root, GROUPS, classify)
    if route == "unknown":
        issues.add("unknown direction")
    if not root.get(NS + "title"):
        issues.add("untitled")
    kinds = {k for k, _, text in spans if text.strip()}
    if "headword" not in kinds:
        issues.add("missing headword")
    # Pair within the same example only. Never zip flattened source/target lists.
    pairs = {g["scope"]: dict(scope=g["scope"], source=[], target=[], references=[], glosses=[])
             for g in groups if g["role"] == "exg"}
    slots = {"example": "source", "construction": "source", "example_translation": "target",
             "cross_reference": "references", "gloss": "glosses"}
    for field in fields:
        slot = slots.get(field["field"])
        text = field["text"].strip()
        if not slot or not text:
            continue
        scope = field["scope"]
        while scope and scope not in pairs:
            scope = scope[:-1]
        if scope:
            pairs[scope][slot].append(text)
    for pair in pairs.values():
        if not pair["source"] or not any(pair[k] for k in ("target", "references", "glosses")):
            issues.add("incomplete example")
    if "translation" in kinds:
        content = "direct"
    elif "example_translation" in kinds and "incomplete example" not in issues:
        content = "phrase_only"
    elif pairs and "incomplete example" not in issues:
        content = "phrase_reference" if any(p["references"] for p in pairs.values()) else "phrase_gloss"
    elif "gloss" in kinds and not pairs and "cross_reference" not in kinds:
        content = "gloss_only"
    elif "expansion" in kinds and not pairs:
        content = "expansion_only"
    elif "context_note" in kinds and not pairs:
        content = "context_only"
    elif "cross_reference" in kinds and not pairs:
        content = "reference_only"
    else:
        content = "unresolved"
        if kinds <= {"headword", "reading", "variant", "punctuation", "hidden"}:
            issues.add("headword without meaning")
        else:
            issues.add("missing translation")
    return dict(direction=route, content=content, groups=groups, fields=fields, spans=spans,
                examples=list(pairs.values()),
                issues=sorted(issues))


def reviewed_values(report):
    def values(*names):
        return [f["text"].strip() for f in report["fields"] if f["field"] in names]
    senses = [g["scope"] for g in report["groups"] if g["role"] == "semb"]
    ownership = [next((i for i, scope in enumerate(senses, 1)
                       if example["scope"][:len(scope)] == scope), None)
                 for example in report["examples"]]
    return dict(direction=report["direction"], example_senses=ownership, reading=values("reading", "target_reading"), pos=values("pos"),
                translation=values("translation"),
                examples=[[e["source"][0], e["target"][0]]
                          if len(e["source"]) == len(e["target"]) == 1 else e
                          for e in report["examples"]])


def main():
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    item, = [d for d in inventory["dictionaries"] if d["id"] == BUNDLE]
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    data = json.loads((FOLDER / "dev.json").read_text())
    if data["meta"]["bundle"] != BUNDLE or data["meta"]["version"] != item["version"]:
        raise ValueError("Check capture identity")
    labels = FOLDER / "reviewed.json"
    reviewed = json.loads(labels.read_text()) if labels.exists() else {}
    totals, dev, issues = defaultdict(Counter), defaultdict(Counter), Counter()
    examples = defaultdict(list)
    requested = {compact(row["raw"]) for row in data["entries"] if row["raw"]}
    matches = defaultdict(list)
    unresolved = Counter()
    with body.open("rb") as stream:
        for n, xml in enumerate(records(stream), 1):
            root = ET.fromstring(xml)
            report = audit(root)
            text = compact("".join(t for k, _, t in report["spans"] if k != "hidden"))
            if text in requested:
                matches[text].append(dict(title=root.get(NS + "title"), id=root.get("id")))
            counts = totals[report["direction"]]
            if report["content"] == "unresolved":
                unresolved[",".join(sorted({f["field"] for f in report["fields"]}))] += 1
            counts["records"] += 1
            counts[report["content"]] += 1
            if not report["issues"]:
                counts["mapped_" + report["content"]] += 1
            counts["deferred" if report["issues"] else "mapped"] += 1
            issues.update(report["issues"])
            for issue in report["issues"]:
                if len(examples[issue]) < 3:
                    examples[issue].append(n)
    if sum(c["records"] for c in totals.values()) != item["bodies"][0]["records"]:
        raise ValueError("Refresh inventory")
    rows = []
    for row in data["entries"]:
        report = audit(ET.fromstring(row["xml"]))
        visible = "".join(t for k, _, t in report["spans"] if k != "hidden")
        aligned = bool(row["raw"]) and compact(visible) == compact(row["raw"])
        counts = dev[report["direction"]]
        counts["total"] += 1
        counts["visible_match"] += aligned
        counts["mapped_and_aligned"] += aligned and not report["issues"]
        expected = reviewed.get(row["word"])
        if expected:
            counts["reviewed"] += 1
            counts["selected_fields_exact"] += reviewed_values(report) == expected
        alternatives = matches.get(compact(row["raw"] or ""), []) if not aligned else []
        rows.append(dict(word=row["word"], raw=row["raw"], aligned=aligned,
                         matching_records=alternatives, **report))
    result = dict(unresolved_layouts=unresolved, totals=totals, development=dev, issues=dict(issues.most_common()),
                  examples=examples, review=rows)
    capture = FOLDER / "exception_lookups.json"
    if capture.exists():
        checks = []
        for row in json.loads(capture.read_text()):
            report = audit(ET.fromstring(row["xml"]))
            visible = "".join(t for k, _, t in report["spans"] if k != "hidden")
            aligned = bool(row["raw"]) and compact(row["raw"]) == compact(visible)
            checks.append(dict(word=row["word"], raw=row["raw"], aligned=aligned, **report))
        (FOLDER / "exceptions_review.json").write_text(json.dumps(
            dict(review=checks), ensure_ascii=False, indent=2))
        print("Exception checks", Counter((r["content"], r["aligned"]) for r in checks))
    (FOLDER / "audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(dict(totals), dict(dev), issues.most_common(8))


if __name__ == "__main__":
    main()
