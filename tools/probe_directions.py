"""Compare sampled directional records with local DictionaryServices text."""
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.directions import OUT
from tools.evaluate import compact


def visible(node):
    if node.get("hidden") in ("true", "1", "hidden"):
        return ""
    return (node.text or "") + "".join(visible(c) + (c.tail or "") for c in node)


def compare(raw, candidates):
    if not raw or not raw.strip():
        return "miss", []
    matches = [c["direction"] for c in candidates
               if compact(visible(ET.fromstring(c["xml"]))) == compact(raw)]
    status = "different" if not matches else "ambiguous" if len(matches) > 1 else "aligned"
    return status, matches


def write_summary(sources, reports):
    lines = ["# Bilingual direction audit", "",
             "Shared counts distinct, case-sensitive XML titles present on both sides of one bundle. "
             "The same spelling can occur in several bundles. Direction codes follow the observed record IDs.",
             "", "Probes compare complete text after removing whitespace and explicitly hidden nodes. "
             "A difference may reflect formatting. A single match on a shared title identifies the returned "
             "direction only. It cannot identify which language the learner intended.", "",
             "Dictionary | Records by direction | Shared | Probes | Single matches | Different | Misses | Ambiguous",
             "---|---|---:|---:|---:|---:|---:|---:"]
    by_bundle = {r["bundle"]: r for r in reports}
    for item in sorted(sources, key=lambda row: -row["shared"]):
        rows = by_bundle[item["bundle"]]["rows"]
        c = Counter(r["status"] for r in rows)
        name = item["name"].removesuffix(".dictionary")
        sides = ", ".join(f"{key} {n:,}" for key, n in item["counts"].items())
        lines.append(f"{name} | {sides} | {item['shared']:,} | {len(rows)} | "
                     f"{c['aligned']} | {c['different']} | {c['miss']} | {c['ambiguous']}")
    (OUT / "report.md").write_text("\n".join(lines) + "\n")


def main():
    from dict_lookup import MacOSDictionary
    db = MacOSDictionary()
    installed = db.list_dictionary_details()
    sources = json.loads((OUT / "summary.json").read_text())
    reports = []
    for item in sources:
        names = [d["name"] for d in installed if d.get("path") and Path(d["path"]).name == item["name"]]
        if len(names) != 1:
            raise ValueError("Cannot identify " + item["name"])
        db.select_dictionary(names[0])
        data = json.loads((OUT / (item["bundle"] + ".json")).read_text())
        rows = []
        for group, words in data["samples"].items():
            for word in words:
                raw = db.lookup(word)
                status, matches = compare(raw, data["examples"][word])
                rows.append(dict(word=word, group=group, status=status, matches=matches, raw=raw))
        reports.append(dict(bundle=item["bundle"], name=names[0], rows=rows))
    (OUT / "live.json").write_text(json.dumps(reports, ensure_ascii=False))
    write_summary(sources, reports)
    for shared in (False, True):
        print("shared" if shared else "unique", Counter(r["status"] for d in reports
              for r in d["rows"] if (r["group"] == "shared") == shared))


if __name__ == "__main__":
    main()
