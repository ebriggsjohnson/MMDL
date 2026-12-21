"""Write a local, offline frequency report with sample cards and XML comparisons."""
from collections import Counter
from html import escape
import json

from tools.frequency_lists import OUT


def main():
    run = json.loads((OUT / "run.json").read_text())
    sources = json.loads((OUT / "sources.json").read_text())
    checks = json.loads((OUT / "xml_checks.json").read_text())
    totals = Counter()
    table, examples = [], []
    for key, expected in run["totals"].items():
        rows = list(map(json.loads, (OUT / (key + ".jsonl")).read_text().splitlines()))
        counts = Counter(r["status"] for r in rows)
        for row in rows:
            counts.update(row["errors"])
        if counts != expected or len(rows) != run["count"] * 3:
            raise ValueError("Incomplete run")
        totals.update(counts)
        bands = list(dict.fromkeys(r["band"] for r in rows))
        filled = [sum(bool(r["output"]) for r in rows if r["band"] == b) for b in bands]
        title = escape(key.replace("_", " "))
        errors = sum(len(r["errors"]) for r in rows)
        table.append(f"<tr><td>{title}</td>" + "".join(f"<td>{n}</td>" for n in
                     [*filled, counts["filled"], counts["miss"], counts["blank"], errors]) + "</tr>")
        examples.append(f"<details><summary>{title} · {escape(rows[0]['dict_name'])}</summary>")
        for band in bands:
            row = next((r for r in rows if r["band"] == band and r["output"]), None)
            if row:
                examples.append(f"<h3>#{row['rank']} · {escape(row['word'])}</h3>"
                                f"<section>{row['output']}</section>")
        if key in checks:
            examples.append("<p>XML comparison · " + escape(str(checks[key]["counts"])) + "</p>")
            for diff in checks[key]["review"]:
                examples.append(f"<h3>{escape(diff['word'])}</h3><b>Saved field</b>"
                                f"<section>{diff['actual']}</section><b>XML comparison</b>"
                                f"<section>{diff['expected']}</section>")
        examples.append("</details>")
    html = """<!doctype html><meta charset=utf-8><meta http-equiv="Content-Security-Policy"
    content="default-src 'none'; style-src 'unsafe-inline'"><title>MMDL frequency review</title>
    <style>body{font:16px/1.5 system-ui;max-width:1050px;margin:3em auto;padding:0 18px;color:#173b40}
    table{width:100%;border-collapse:collapse}th,td{padding:8px;text-align:right}
    th:first-child,td:first-child{text-align:left}tr:nth-child(even),section{background:#f3f7f5}
    section{padding:16px;margin:8px 0;max-height:330px;overflow:auto}
    summary{cursor:pointer;padding:12px 0;font-weight:600}details{border-bottom:1px solid #bad2cd}
    </style><h1>Frequency review</h1>"""
    html += f"<p>{totals['filled']} filled · {totals['miss']} lookup misses · {totals['blank']} empty fields after lookup</p>"
    html += f"<p>Each rank range includes {run['count']} randomly sampled items per list. Counts show filled fields. Multiple formats share words. Successful rendering alone cannot verify the intended meaning.</p>"
    html += "<table><tr><th>List and format</th><th>1–500</th><th>501–5k</th><th>5k+1–10k</th><th>Filled</th><th>Miss</th><th>Blank</th><th>Errors</th></tr>"
    html += "".join(table) + "</table><h2>Card samples and differences</h2>"
    html += "<p>XML comparison uses the selected fields only. Differences can include metadata or nested senses that the renderer omits. These cases need review.</p>"
    html += "".join(examples) + "<h2>Frequency sources</h2>"
    for name, meta in sources.items():
        html += f'<p><a href="{escape(meta["url"])}">{escape(name)}</a></p>'
    html += "<small>Package SHA-256 " + escape(run["package"]) + "</small>"
    (OUT / "report.html").write_text(html)
    print(totals)


if __name__ == "__main__":
    main()
