"""Compare observed class prevalence across non-Apple dictionary bundles."""
from collections import Counter
import json
from pathlib import Path

from tools.census import OUT, save

MARKERS = ("msDict", "gramb", "synList", "msThes")
FIELDS = ("hw", "ph", "pos", "ps", "df", "trans", "ex", "syn", "trg")


def family(counts, n):
    if min(counts.get("msDict", 0), counts.get("gramb", 0)) > n * 0.05:
        return "mixed"
    if counts.get("synList", 0) > n / 2:
        return "synList"
    marker = max(MARKERS, key=lambda key: counts.get(key, 0))
    return marker if counts.get(marker, 0) > n / 2 else "review"


def main():
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    names = {d["id"]: d["bundle"].removesuffix(".dictionary") for d in inventory["dictionaries"]}
    summary = json.loads((OUT / "summary.json").read_text())
    rows = []
    totals = Counter()
    layouts, paths = set(), set()
    for key, entry in sorted(summary["databases"].items()):
        bundle = key.split("/")[0]
        if bundle == "com.apple.dictionary.AppleDictionary":
            continue
        result = json.loads((OUT / entry["file"]).read_text())
        if result["identity"][1] != key:
            raise ValueError("Report identity mismatch")
        stats = result["counts"]
        n = result["records"] - len(result["errors"])
        counts = stats.get("entries_with_class", {})
        totals.update(counts)
        layouts.update(stats.get("layouts", {}))
        paths.update(stats.get("paths", {}))
        rows.append(dict(name=names[bundle], key=key, parsed=n,
                         family=family(counts, n), fields=counts))
    groups = Counter(r["family"] for r in rows)
    overview = dict(databases=len(rows), parsed=sum(r["parsed"] for r in rows),
                    families=groups, classes=len(totals), paths=len(paths), layouts=len(layouts))
    print(overview)
    save(OUT / "families.json", dict(summary=overview, entries_with_class=totals, rows=rows))
    lines = ["# Dictionary XML comparison", "",
             "Share of successfully parsed records containing each class, including hidden elements. "
             "Mixed means both msDict and gramb occur in over 5% of records each. "
             "Otherwise synList takes priority, then the leading marker, each requiring majority coverage. "
             "These are structural clues, not field accuracy scores. Apple Dictionary is excluded.", "",
             "Dictionary | Group | Parsed | " + " | ".join(FIELDS),
             "---|---|---:|" + "|".join(["---:"] * len(FIELDS))]
    for r in sorted(rows, key=lambda row: (row["family"], row["name"])):
        values = [f"{r['fields'].get(k, 0)/r['parsed']:.1%}" if r["parsed"] else "—" for k in FIELDS]
        lines.append(f"{r['name']} | {r['family']} | {r['parsed']:,} | " + " | ".join(values))
    (OUT / "families.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
