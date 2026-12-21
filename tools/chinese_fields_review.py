"""Compare saved Chinese preset field output to independently aligned XML."""
import json
from collections import Counter
from xml.etree import ElementTree as ET

from entry_parser import parse_entry
from formatter import render_entry
from profiles import CHINESE_SAMPLE
from tools.frequency_review import OUT, open_index
from tools.sdcc import select_candidate
from tools.sdcc_duplicates import CAPTURE


def records(group):
    if group == "duplicates":
        for line in CAPTURE.read_text().splitlines():
            row = json.loads(line)
            yield row["word"], row["raw"], [ET.fromstring(x) for x in row["entries"]], None
    else:
        with open_index("SDCC") as index:
            for line in next(OUT.glob("*xiandai*pos.jsonl")).read_text().splitlines():
                row = json.loads(line)
                yield row["query"], row["raw"], [
                    r for kind, r in index.find(row["query"]) if kind == "exact"], row["output"]


def review(group):
    counts = Counter()
    differences = []
    for word, raw, roots, stored in records(group):
        if not raw:
            counts["miss"] += 1
            continue
        expected, status = select_candidate(roots, raw)
        if not expected:
            counts[status] += 1
            continue
        counts["verified_source"] += 1
        parsed = parse_entry(word, raw, CHINESE_SAMPLE)
        def output(entry):
            return render_entry(entry, {"pos", "definitions", "examples"}, CHINESE_SAMPLE)
        actual, wanted = output(parsed), output(expected)
        counts["exact"] += actual == wanted
        if stored is not None:
            counts["saved_matches"] += stored == actual
        for field in CHINESE_SAMPLE["chinese_fields"]:
            value = parsed.sections.get(field)
            if value:
                counts[field] += 1
                if value != expected.sections.get(field):
                    counts["check_" + field] += 1
                    differences.append([word, field, value, expected.sections.get(field)])
        if actual != wanted:
            differences.append([word, "meaning", actual, wanted])
    print(group, counts, [x[0] for x in differences if x[1] != "meaning"][:15])
    (OUT / ("fields_" + group + ".json")).write_text(json.dumps(
        dict(counts=counts, differences=differences), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    for name in ("frequency", "duplicates"):
        review(name)
