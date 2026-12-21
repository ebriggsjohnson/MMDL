"""Compare text parsing with aligned dictionary markup or reviewed annotations."""
import argparse
import hashlib
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from entry_parser import ParsedEntry, Sense, parse_entry
from profiles import BUILTIN_PROFILES, default_profile_id_for_dict


def spans(node, token):
    return [e for e in node.iter() if token in e.get("class", "").split()]


def content(node):
    return "".join(node.itertext()).strip()


def compact(text):
    return "".join(text.split())


def reference(row):
    """Accept only SDCC layouts whose tagged fields reconstruct the lookup."""
    root = ET.fromstring(row["xml"])
    groups = spans(root, "sg")
    readings = spans(root, "ph")
    if len(groups) != 1 or len(readings) != 1:
        return None
    entry = ParsedEntry(pronunciation=content(readings[0]))
    reconstructed = row["word"] + entry.pronunciation
    for block in spans(groups[0], "se2"):
        fields = [list(map(content, spans(block, key))) for key in ("sn", "pos", "reg", "df")]
        if any(len(items) > 1 for items in fields) or not fields[-1]:
            return None
        number, pos, register, definition = ["".join(items) for items in fields]
        examples = list(map(content, spans(block, "ex")))
        reconstructed += number + pos + register + definition + "".join(examples)
        entry.senses.append(Sense(number, pos, (register + definition).rstrip("。"),
                                  [x.lstrip("|｜ ").rstrip("。") for x in examples]))
    if entry.senses and compact(reconstructed) == compact(row["raw"]):
        return asdict(entry)


def fields(entry):
    senses = entry["senses"]
    return dict(pronunciation=entry["pronunciation"], sections=entry["sections"],
                **{key: [s[key] for s in senses] for key in ("number", "pos", "definition", "examples")})


def missing(row, actual, profile):
    # Diagnostic only. Repeated characters and punctuation can hide omissions.
    source = row["raw"].strip().removeprefix(row["word"])
    for label, key in profile.get("sections", {}).items():
        if key in actual.sections:
            source = source.replace(label, "", 1)
    output = actual.pronunciation + "".join(actual.sections.values())
    for sense in actual.senses:
        output += sense.number + sense.pos + sense.definition + "".join(sense.examples)
    source = compact(source).translate(str.maketrans("", "", "。|｜"))
    return "".join((Counter(source) - Counter(output)).elements())


def evaluate(data, profile, parse=parse_entry):
    counts = Counter()
    failures = []
    for row in data["entries"]:
        counts["total"] += 1
        if not row["raw"]:
            counts["miss"] += 1
            continue
        result = parse(row["word"], row["raw"], profile)
        actual = asdict(result)
        lost = missing(row, result, profile)
        expected = row.get("reviewed")
        if expected is None and data["meta"]["bundle"] == "com.apple.dictionary.zh_CN.SDCC":
            expected = reference(row)
        errors = []
        if expected is None:
            counts["unscored"] += 1
        else:
            counts["scored"] += 1
            got = fields(actual)
            for key, value in fields(expected).items():
                if got[key] != value:
                    errors.append(key)
                    counts[key + "_errors"] += 1
            if not errors:
                counts["exact"] += 1
        if lost:
            counts["possible_loss"] += 1
        if errors or lost or expected is None:
            failures.append(dict(word=row["word"], raw=row["raw"], missing=lost,
                                 errors=errors, actual=actual, expected=expected))
    fingerprint = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    return dict(meta=data["meta"], capture=fingerprint, counts=dict(counts), review=failures)


def compare(before, after):
    if before["capture"] != after["capture"]:
        raise ValueError("Reports must use the same capture and annotations")
    def problems(report):
        return {(r["word"], error) for r in report["review"]
                for error in r["errors"] + (["possible_loss"] if r["missing"] else [])}
    old, new = problems(before), problems(after)
    return dict(fixed=sorted(old - new), regressed=sorted(new - old))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--profile", choices=BUILTIN_PROFILES)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    data = json.loads(args.capture.read_text(encoding="utf8"))
    profile = args.profile or default_profile_id_for_dict(data["meta"]["dictionary"])
    result = evaluate(data, BUILTIN_PROFILES[profile])
    result["profile"] = profile
    print(json.dumps(result["counts"], indent=2))
    if args.baseline:
        result["changes"] = compare(json.loads(args.baseline.read_text(encoding="utf8")), result)
        print(json.dumps(result["changes"], ensure_ascii=False))
    if args.report:
        with args.report.open("x", encoding="utf8") as file:
            json.dump(result, file, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
