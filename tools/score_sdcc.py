"""Compare both extractors on independently annotated SDCC lookups only."""
import argparse
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from xml.etree import ElementTree as ET

from entry_parser import parse_entry
from profiles import CHINESE_SAMPLE
from tools.evaluate import fields
from tools.sdcc import candidate, select_candidate


def reviewed_fields(entry):
    values = fields(entry)
    values["cross_reference"] = [s.get("cross_reference", "") for s in entry["senses"]]
    values["subentries"] = entry.get("subentries", [])
    values["sense_subentries"] = [s.get("subentries", []) for s in entry["senses"]]
    for key in ("origin", "alternate_form"):
        values[key] = [s.get(key, "") for s in entry["senses"]]
    values["subsenses"] = [s.get("subsenses", []) for s in entry["senses"]]
    return values


def score(data):
    if data["meta"]["bundle"] != "com.apple.dictionary.zh_CN.SDCC":
        raise ValueError("Expected SDCC")
    totals = {"text": Counter(), "xml": Counter()}
    failures = []
    unreviewed = 0
    for row in data["entries"]:
        if "reviewed" not in row:
            unreviewed += 1
            continue
        expected = reviewed_fields(row["reviewed"])
        raw = row["raw"]
        if "entries" in row:
            xml, status = select_candidate((ET.fromstring(x) for x in row["entries"]), raw)
            reasons = [status]
        else:
            xml, reasons = candidate(ET.fromstring(row["xml"]), raw)
        text = parse_entry(row["word"], raw, CHINESE_SAMPLE) if raw else None
        for name, entry in (("text", text), ("xml", xml)):
            counts = totals[name]
            counts["reviewed"] += 1
            if entry is None:
                counts["deferred"] += 1
                errors = reasons if name == "xml" else ["no lookup"]
            else:
                actual = reviewed_fields(asdict(entry))
                errors = [key for key in expected if expected[key] != actual[key]]
                counts.update(key + "_errors" for key in errors)
                counts["wrong" if errors else "exact"] += 1
            if errors:
                failures.append(dict(word=row["word"], method=name, errors=errors))
    for counts in totals.values():
        n = counts["reviewed"]
        counts["exact_rate"] = counts["exact"] / n if n else None
        counts["coverage"] = (n - counts["deferred"]) / n if n else None
    return dict(unreviewed=unreviewed, totals=totals, failures=failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    print(json.dumps(score(json.loads(args.capture.read_text())), ensure_ascii=False, indent=2))
