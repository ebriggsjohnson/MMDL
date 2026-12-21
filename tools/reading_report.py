"""Local XML, text-preset and Anki comparisons. No network or browser libraries."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from tools.universal_audit import OUT

HEADER = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Dictionary field comparison</title>
<style>
body{font:17px/1.65 system-ui;background:#f5f6f3;color:#172e36;margin:30px auto;padding:0 18px;max-width:1180px}
header{background:#153d43;color:white;padding:16px 24px;border-radius:12px}
h1{font-size:26px;margin:0}h2{margin:24px 0 6px}p{margin:5px 0 12px}
a{color:#126356}nav{margin:12px 0}details{background:white;border-radius:10px;padding:12px 16px;margin:8px 0}
summary{color:#095c57;font-weight:650;cursor:pointer}section{display:grid;grid-template-columns:1fr 1fr;gap:22px}
article{overflow-wrap:anywhere;max-height:510px;overflow:auto;padding:10px 0}
h3{font-size:15px;margin:0 0 10px;color:#476267}small{color:#596a6e}
.mmdl-definition_reading,.mmdl-example_reading{color:#914600;background:#fff1de;padding:0 4px;border-radius:5px}
.mmdl-definitions{font-weight:650;color:#055951}.mmdl-examples{color:#46566d}
@media(max-width:720px){section{display:block}article{max-height:340px}}
</style><header><h1>Dictionary field comparison</h1>
Six Chinese entries where the text preset and XML differed, followed by saved translation and reading examples.</header>"""
GROUPS = [("sdcc", "Chinese", "The same six entries in both formats. These examples compare definitions and examples only. Both parsers use the same dictionary."),
          ("pairs_en_zh_cn", "English → Chinese", "Pinyin appears beside its translation. The dictionary only supplies readings for some examples."),
          ("pairs_ja_zh_cn", "Japanese → Chinese", "Highlighted readings come from the translation group in the dictionary."),
          ("frequency_ko", "Korean → English", "The original lookup returns a parent entry. The answer uses the explicitly named adverb.")]


def main():
    run = json.loads((OUT / "reading_checks.json").read_text())
    assert run["package"] == sha256(Path("dist/mmdl-fields.ankiaddon").read_bytes()).hexdigest()
    src = OUT.parent / "frequency"
    diff = {r["word"]: r for r in json.loads((src / "sdcc_comparison.json").read_text())["rows"]
            if not r["preset_render"]}
    html = [HEADER, "<nav>" + " · ".join(f'<a href="#{key}">{title}</a>' for key,title,_ in GROUPS) + "</nav>"]
    for key, title, description in GROUPS:
        rows = [r for r in run["samples"] if r["source"] == key]
        if key == "sdcc":
            assert set(diff) == {r["word"] for r in rows}
            rows.sort(key=lambda r: len(r["output"]))
        html.append(f'<h2 id="{key}">{title}</h2><p>{description}</p>')
        for i, row in enumerate(rows):
            word = row["word"]
            html.append(f'<details{" open" if i == 0 else ""}><summary>{escape(word)}</summary>')
            if key == "sdcc":
                html.append(f'<p><small>Original lookup</small><br>{escape(row["raw"])}</p>')
                preset = diff[word]["preset"]
                left = "<h3>Text preset · extracted fields</h3>" + "".join(
                    f'<b>{part.title()}</b><p>{"<br>".join(map(escape, preset[part])) or "—"}</p>'
                    for part in ("definitions", "examples"))
            else:
                left = "<h3>Original lookup</h3>" + escape(row["raw"])
            # Output is HTML emitted by the packaged renderer from escaped XML text.
            html.append(f'<section><article>{left}</article><article><h3>Saved XML-based answer</h3>'
                        + row["output"] + '</article></section></details>')
    (OUT / "readings.html").write_text("".join(html))
    print(len(run["samples"]), "saved examples")


if __name__ == "__main__":
    main()
