"""Offline NOAD field audit. Preserve XML order and sense boundaries."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.body import NS, records
from tools.evaluate import compact
from tools.xml_fields import collect

FIELDS = {"hw": "headword", "syl_txt": "syllabification", "pos": "pos",
          "df": "definition", "ex": "example", "etym": "origin",
          "xrg": "cross_reference", "inf": "inflection", "reg": "register",
          "sn": "number", "gg": "grammar", "sj": "subject", "ge": "region",
          "vg": "variant", "l": "subheadword", "note": "note", "fg": "form"}
GROUPS = {"se1", "se2", "msDict", "subEntryBlock", "subEntry", "vg", "infg", "lg"}
IGNORED = {"hidden", "ipa"}


def classify(node, path, tokens, issues):
    role = path[-1]
    if role == "ph":
        if not {"t_IPA", "t_respell"}.intersection(tokens):
            issues.add("unrecognized pronunciation")
        return "ipa" if "t_IPA" in tokens else "respelling"
    if "ty_label" in tokens:
        return "section_label"
    if "sn" in tokens:
        return "number"
    if role == "sy" and "infg" in path:
        return "inflection_label"
    if role == "xrg" and node.get(NS + "def") and "msDict" in path:
        return "reference_definition"
    owner = FIELDS.get(role)
    if owner in ("definition", "example") and "msDict" not in path:
        issues.add("outside main sense")
    return owner


def audit(root):
    groups, fields, spans, issues = collect(root, GROUPS, classify)
    kinds = {k for k, _, text in spans if text.strip()}
    if not root.get(NS + "title"):
        issues.add("untitled")
    if "headword" not in kinds or not kinds.intersection({"definition", "reference_definition"}):
        issues.add("missing headword or definition")
    return dict(groups=groups, fields=fields, spans=spans, issues=sorted(issues))


def visible(report):
    return "".join(text for key, _, text in report["spans"] if key not in IGNORED)


def main():
    folder = Path("datasets/step5")
    folder.mkdir(exist_ok=True, parents=True)
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    item, = [d for d in inventory["dictionaries"] if d["id"] == "com.apple.dictionary.NOAD"]
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    totals, issues, fields, dev = Counter(), Counter(), Counter(), Counter()
    examples = defaultdict(list)
    with body.open("rb") as stream:
        for n, xml in enumerate(records(stream), 1):
            report = audit(ET.fromstring(xml))
            totals["records"] += 1
            totals["deferred" if report["issues"] else "mapped"] += 1
            fields.update({key for key, _, text in report["spans"] if text.strip()})
            issues.update(report["issues"])
            for issue in report["issues"]:
                if len(examples[issue]) < 3:
                    examples[issue].append(n)
    if totals["records"] != item["bodies"][0]["records"]:
        raise ValueError("Refresh inventory")
    rows = []
    for row in json.loads(Path("datasets/oxford/dev.json").read_text())["entries"]:
        report = audit(ET.fromstring(row["xml"]))
        aligned = bool(row["raw"]) and compact(visible(report)) == compact(row["raw"])
        dev["total"] += 1
        dev["visible_match"] += aligned
        dev["mapped_and_aligned"] += aligned and not report["issues"]
        rows.append(dict(word=row["word"], raw=row["raw"], aligned=aligned, **report))
    result = dict(totals=totals, development=dev, records_with_field=fields,
                  issues=dict(issues.most_common()), examples=examples, review=rows)
    (folder / "noad.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(totals, dev, issues.most_common(8))


if __name__ == "__main__":
    main()
