"""Create a local cross-language report from the packaged add-on checks."""
from collections import Counter, defaultdict
import json
from statistics import median

from dictionary_metadata import language_name
from tools.language_lists import FOLDER, LEIPZIG


def label(code):
    return language_name({"zh_cn": "zh_CN", "zh_tw": "zh_TW"}.get(code, code))


def summarize(rows):
    lengths = [len(row["raw"].strip()) for row in rows if row["output"]]
    return (len(rows), len(lengths), median(lengths) if lengths else 0,
            sum(n >= 1000 for n in lengths), sum(n >= 3000 for n in lengths),
            sum(len(row["errors"]) for row in rows))


def main():
    report = json.loads((FOLDER / "run.json").read_text())
    if [len(report[k]) for k in ("frequency", "pairs", "controls")] != [49, 75, 84]:
        raise ValueError("Incomplete run or changed language coverage")
    frequency, extra, controls = [], [], []
    groups = defaultdict(list)
    details = []
    reference = {}
    for section, dest in [("frequency", frequency), ("pairs", extra), ("controls", controls)]:
        for key, info in report[section].items():
            rows = list(map(json.loads, (FOLDER / (section + "_" + key + ".jsonl")).read_text().splitlines()))
            data = summarize(rows)
            assert data[1] == info["counts"].get("filled", 0)
            dest.extend(rows)
            if section == "controls":
                continue
            assert len(rows) == 300
            if section == "frequency":
                code = key
                reference[code] = [r["word"] for r in rows]
                target = "English" if code not in ("ro", "bg") else label(code)
            else:
                code, target = next((k, label(key[len(k)+1:])) for k in reference if key.startswith(k + "_"))
                assert reference[code] == [r["word"] for r in rows]
            groups[code].append((data[1], target))
            source = "Wikipedia" if code in LEIPZIG else "HKCanCor" if code == "yue" else "Subtitles"
            details.append((label(code), target, source, *[info["counts"].get(k, 0) for k in
                           ("1-500", "501-2000", "2001-4500")], data[1], data[2], info["name"]))
    lines = ["# Whole-entry results in Anki", "",
             "Each language contributed 100 items per rank band. The same 300 inputs were replayed for each available target language. Each lookup used the recommended dictionary in whole-entry mode. A filled field does not verify the meaning or language of the answer.",
             "", "The balanced comparison uses English as the target when offered. Corpus sources vary. The Thai list includes malformed text, and some lists include names, fragments and words in other languages. The layout controls use dictionary titles instead of frequency samples.",
             "", "| Sample | Checks | Filled | Median characters on hits | ≥1,000 | ≥3,000 | Technical errors |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, rows in [("Balanced", frequency)] + [
            (band, [r for r in frequency if r["band"] == band]) for band in ("1-500","501-2000","2001-4500")] + [
            ("All choices", frequency + extra), ("Layout controls", controls)]:
        lines.append("| " + " | ".join(map(str, (name, *summarize(rows)))) + " |")
    print("\n".join(lines[-6:]))
    lines += ["", "## Same inputs across dictionaries", "",
              "| Input | Choices | Fewest filled | Most filled |", "|---|---:|---|---|"]
    for code, values in sorted(groups.items()):
        if len(values) > 1:
            a, b = min(values), max(values)
            lines.append(f"| {label(code)} | {len(values)} | {a[1]} ({a[0]}) | {b[1]} ({b[0]}) |")
            if code == "en":
                print(lines[-1])
    lines += ["", "## All guided choices", "",
              "| Input | Target | Source | 1–500 | 501–2,000 | 2,001–4,500 | Total | Median characters | Dictionary |",
              "|---|---|---|---:|---:|---:|---:|---:|---|"]
    lines += ["| " + " | ".join(map(str, r)) + " |" for r in sorted(details)]
    (FOLDER / "report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
