"""Local field-by-field review of the saved Chinese Anki notes."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from formatter import render_entry
from entry_parser import parse_entry
from profiles import CHINESE_SAMPLE, profile_parts, part_label
from tools.frequency_lists import OUT


def main():
    folder = OUT / "chinese_parts"
    digest = sha256(Path("dist/mmdl-fields.ankiaddon").read_bytes()).hexdigest()
    for location in (folder, OUT):
        assert json.loads((location / "run.json").read_text())["package"] == digest
    key = "zh_cn_xiandai_hanyu_sample_"
    differences = json.loads((OUT / "xml_checks.json").read_text())[key+"pos"]["review"]
    checks = {item["word"]: item for item in differences}
    fields = profile_parts(CHINESE_SAMPLE)
    rows = {field: list(map(json.loads, (folder / (key+field+".jsonl")).read_text().splitlines()))
            for field in fields}
    combined = list(map(json.loads, (OUT / (key+"pos.jsonl")).read_text().splitlines()))
    assert all(len(rows[f]) == len(combined) for f in fields)
    panels = []
    for i, row in enumerate(combined):
        word = row["word"]
        entry = parse_entry(row["query"], row["raw"], CHINESE_SAMPLE)
        answers = []
        for field in fields:
            saved = rows[field][i]
            assert not saved["errors"] and saved["parts"] == [field]
            assert (saved["word"], saved["raw"]) == (word, row["raw"])
            assert saved["output"] == render_entry(entry, {field}, CHINESE_SAMPLE), (field, word)
            if saved["output"]:
                answers.append(f'<dt>{escape(part_label(field))}</dt><dd>{saved["output"]}</dd>')
        if not answers:
            continue
        label = " · check meaning" if word in checks else ""
        panel = (f'<details><summary>{escape(word)} · #{row["rank"]}{label}</summary>'
                 f'<section><article><h3>Original lookup</h3>{escape(row["raw"])}</article>'
                 f'<article><h3>Separate Anki fields</h3><dl>{"".join(answers)}</dl></article></section>')
        if word in checks:
            panel += '<h3>XML comparison for part of speech, definition and examples</h3>' + checks[word]["expected"]
        panels.append((word not in checks, i, panel + "</details>"))
    html = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Chinese field review</title><style>
body{font:17px/1.6 system-ui;background:#f1f6f4;color:#163532;max-width:1040px;margin:auto;padding:20px}
details{background:white;margin:8px 0;border-radius:10px;padding:12px}summary{cursor:pointer;color:#175e54;font-weight:bold}
section{display:grid;grid-template-columns:1fr 1fr;gap:24px}article{overflow-wrap:anywhere}
dt{font-weight:bold;color:#14665e}dd{margin:0 0 16px}h3{font-size:16px}
@media(max-width:700px){section{display:block}}</style>
<h1>现代汉语规范词典</h1>
<p>Expand a word to compare the original lookup with the eight fields tested separately in Anki.
Empty fields are hidden. The XML comparison covers 202 of 300 queries.
Six differences are shown first. Agreement alone cannot establish the intended meaning.</p>"""
    (folder / "review.html").write_text(html + "".join(x for _, _, x in sorted(panels)))
    print(len(combined)*len(fields), "saved fields checked,", len(panels), "entries shown")


if __name__ == "__main__":
    main()
