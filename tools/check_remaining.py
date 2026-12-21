"""Replay the saved SDCC exceptions against the complete local ledger."""
import json
from collections import Counter, defaultdict
from pathlib import Path

from tools.evaluate import compact


def main():
    folder = Path("datasets/step5")
    rows = {r["n"]: r for r in json.loads((folder / "sdcc_flag_lookups.json").read_text())}
    matches = defaultdict(list)
    counts = Counter()
    differences = []
    with (folder / "sdcc.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            text = compact("".join(v for k, v in row["spans"] if k != "hidden"))
            if text:
                matches[text].append(row["id"])
            if row["issues"]:
                counts["images" if any("image" in i for i in row["issues"]) else "other"] += 1
            elif row["n"] in rows:
                saved = rows[row["n"]]
                raw = compact(saved["raw"] or "")
                if raw and raw == text:
                    counts["aligned"] += 1
                else:
                    differences.append(dict(word=saved["word"], id=row["id"], raw=raw))
    for row in differences:
        row["hits"] = matches.get(row.pop("raw"), [])
        counts["other_record" if len(row["hits"]) == 1 else "unresolved"] += 1
    (folder / "sdcc_mismatch_trace.json").write_text(json.dumps(differences, ensure_ascii=False))
    print(counts)


if __name__ == "__main__":
    main()
