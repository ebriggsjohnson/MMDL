"""Write offline visual comparisons for audited Oxford development entries."""
import json
from collections import defaultdict
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.evaluate import compact
from tools.noad import audit, visible

FOLDER = Path("datasets/step5")
STYLE = """<!doctype html><meta charset="utf-8"><title>Oxford field review</title>
<style>
body{margin:32px auto;padding:0 18px;max-width:1200px;background:#f3f5f7;color:#152834;
font:16px/1.48 system-ui}article{border-radius:12px;background:white;padding:20px;margin:18px 0}
section{display:grid;grid-template-columns:1fr 1.2fr;gap:22px}h2{margin:0 0 12px}
small,label{font-size:13px;color:#146959}aside{color:#963715;overflow-wrap:anywhere}
table{border-collapse:collapse;width:100%}td{padding:4px 6px;border-bottom:1px solid #e5ebef;
vertical-align:top;overflow-wrap:anywhere}td:first-child{color:#146959;font-size:13px;width:32%}
tr.group{background:#eef5f6;font-weight:600}p{margin:5px 0}a{color:#126158}
@media(max-width:760px){section{display:block}body{padding:0 4px}}
</style>"""


def panel(row):
    groups = {tuple(g["scope"]): g["role"] for g in row["groups"]}
    cells = []
    previous = None
    for field in row["fields"]:
        scope = tuple(field["scope"])
        if previous != scope:
            labels = []
            for i, number in enumerate(scope, 1):
                role = groups[scope[:i]]
                name = {"se1": "Section", "msDict": "Meaning", "semb": "Sense",
                        "gramb": "Grammar", "trg": "Target", "exg": "Example",
                        "lg": "Labels", "infg": "Inflections", "cn": "Context",
                        "subEntry": "Subentry"}.get(role, role)
                labels.append(f"{name} {number}")
            cells.append('<tr class="group"><td colspan="2">' +
                         escape(" / ".join(labels) or "Entry") + "</td></tr>")
            previous = scope
        cells.append("<tr><td>" + escape(field["field"].replace("_", " ")) +
                     "</td><td>" + escape(field["text"]) + "</td></tr>")
    problems = list(row["issues"])
    if not row["aligned"]:
        problems.insert(0, "Lookup differs from XML" if row["raw"] else "No lookup")
        matches = [m["title"] for m in row.get("matching_records", []) if m["title"]]
        if matches:
            problems.append("Visible text matches " + ", ".join(matches))
    status = escape(" · ".join(problems)) or "All spans mapped and visible text aligned"
    kind = row.get("content")
    if kind in ("context_only", "phrase_only", "reference_only", "expansion_only",
                "gloss_only", "phrase_reference", "phrase_gloss"):
        status += " · " + kind.replace("_", " ").capitalize() + " (no direct translation)"
    return (f'<article><h2>{escape(row["word"])} <small>{escape(row.get("direction", ""))}</small></h2>'
            f'<aside>{status}</aside><section><div><label>DictionaryServices</label>'
            f'<p>{escape(row["raw"] or "No lookup")}</p></div><table>'
            + "".join(cells) + "</table></section></article>")


def english_checks(folder):
    expected = json.loads((folder / "reviewed.json").read_text())
    checks = {}
    for row in json.loads((folder / "dev.json").read_text())["entries"]:
        word = row["word"]
        if word not in expected:
            continue
        report = audit(ET.fromstring(row["xml"]))
        values = defaultdict(list)
        for field in report["fields"]:
            values[field["field"]].append(field["text"].strip().rstrip("."))
        errors = [k for k, v in expected[word].items() if values[k] != v]
        checks[word] = dict(errors=errors, aligned=compact(visible(report)) == compact(row["raw"]),
                            issues=report["issues"])
    if set(checks) != set(expected):
        raise ValueError("Missing English review rows")
    (folder / "checks.json").write_text(json.dumps(checks, indent=2))
    print("English reviewed", len(checks), "failed", sum(
        bool(c["errors"] or c["issues"] or not c["aligned"]) for c in checks.values()))


def main():
    sources = [("New Oxford American Dictionary", FOLDER / "noad.json"),
               ("牛津英汉汉英词典", FOLDER / "bilingual/audit.json")]
    exceptions = FOLDER / "bilingual/exceptions_review.json"
    if exceptions.exists():
        sources.append(("Oxford bilingual · flagged records", exceptions))
    for title, source in sources:
        rows = json.loads(source.read_text())["review"]
        rows.sort(key=lambda row: (row["aligned"], not row["issues"]))
        page = STYLE + f"<h1>{title}</h1><p>Development entries · {len(rows)} lookups. " \
               "Group IDs show nesting within the XML. Mapping does not verify meaning.</p>"
        source.with_suffix(".html").write_text(page + "".join(map(panel, rows)))
    if (FOLDER / "english/reviewed.json").exists():
        english_checks(FOLDER / "english")


if __name__ == "__main__":
    main()
