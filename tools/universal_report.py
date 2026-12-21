"""Local side-by-side field review. Raw dictionary text stays under datasets/."""
from collections import Counter
from html import escape, unescape
from hashlib import sha256
from pathlib import Path
import re
import json
from xml.etree import ElementTree as ET

from dictionary_sources import SOURCES
from structured import PARTS, extract
from tools.language_lists import FOLDER
from tools.layout_checks import DEST
from tools.universal_audit import OUT

HEAD = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>MMDL • Dictionary fields</title>
<style>
body{font:16px/1.5 system-ui;background:#f4f6f4;color:#18303a;margin:0 auto;padding:24px;max-width:1140px}
h1{letter-spacing:-1px;margin:0}h2{font-size:20px}p{margin:8px 0 16px}
header{border-radius:16px;padding:22px;background:#153f47;color:white}
small{color:#4d6672}nav{position:sticky;top:0;padding:14px 0;background:#f4f6f4;z-index:1}
select{font-size:16px;max-width:100%;width:100%;padding:10px;border-radius:9px}
summary{cursor:pointer;color:#16665d;font-weight:650}main{background:white;padding:18px;border-radius:14px}
section{display:grid;grid-template-columns:1fr 1fr;gap:26px}article{min-width:0;overflow-wrap:anywhere}
dt{font-size:13px;font-weight:600;color:#236d67}dd{margin:2px 0 8px;border-bottom:1px solid #eee;padding-bottom:8px}
details{background:#fff5dd;border-radius:10px;margin:12px 0;padding:12px;overflow-wrap:anywhere}
.tag{background:#d7ece7;color:#16514e;border-radius:6px;padding:3px 8px}
@media(max-width:720px){section{display:block}body{padding:10px}}
</style><header><h1>Dictionary fields</h1>
Choose a dictionary to compare a sample entry with the fields MMDL found. Results are local to this computer.</header>"""


COMPARISONS = {
    "opposite_direction": "Plain lookup matched the reverse direction",
    "secondary_header": "Plain lookup omitted a secondary header",
    "compound_links": "Plain lookup included hidden compound links",
    "subentry": "Selected a matching subentry inside the plain answer",
    "another_entry": "Plain lookup matched a different entry",
    "unverified": "Source difference still unresolved",
}


def review_rows(rows):
    for reason, label in COMPARISONS.items():
        matches = [r for r in rows if r["comparison"] == reason]
        if not matches:
            continue
        yield f'<details><summary>{escape(label)} · {len(matches)}</summary>'
        for row in matches:
            title = escape(row["word"])
            if row["target"]:
                title += " → " + escape(row["target"])
            yield (f'<details><summary>{title}</summary><section>'
                   f'<article><small>Plain lookup opening</small><p dir="auto">{escape(row["raw"])}</p></article>'
                   f'<article><small>Selected source opening</small><p dir="auto">{escape(row["source"])}</p>'
                   '</article></section></details>')
        yield '</details>'


def panel(bundle, name, audit, replay, choices):
    rows = json.loads((DEST / (bundle + ".json")).read_text())["rows"]
    # Prefer a short aligned example with more than one meaningful field.
    candidates = []
    for r in rows:
        article = extract(ET.fromstring(r["xml"]), bundle)
        if article.issues or not r["word"]:
            continue
        weight = (r["status"] == "aligned", bool(article.values("definitions") or article.values("synonyms")),
                  bool(article.values("examples")), -abs(len(r["raw"] or "") - 280))
        candidates.append((weight, r, article))
    parts = [f'<h2>{escape(name)}</h2>']
    c = audit["counts"]
    parts.append(f'<p>{c.get("meaning",0):,} / {c["records"]:,} records with a definition, translation or synonym. '
                 f'{c.get("partial",0):,} partial · {c.get("deferred",0):,} image cases deferred.</p>')
    if replay:
        for filename, result in replay["results"].items():
            counts = result["counts"]
            side = result["direction"] or "Same language"
            actual = choices[filename]["counts"]
            parts.append(f'<p><span class="tag">{escape(side)}</span> {actual["filled"]} of 300 definition fields filled in Anki. '
                         f'{counts.get("different_article",0)} differed from the plain-text result.</p>')
            if (counts["usable"] != actual["filled"] or actual["technical_errors"] or
                    actual["changed_raw"] or result["digest"] != choices[filename]["digest"]):
                raise ValueError(filename)
            raw = {r["word"]:r["raw"] for r in map(json.loads, (FOLDER / filename).read_text().splitlines())}
            for kind, (word, output) in choices[filename].get("samples", {}).items():
                # Only render text. Ignore markup even if a capture has been modified.
                lines = [escape(unescape(re.sub(r"<[^>]*>", "", line))) for line in output.split("<br>")]
                title = escape(kind + " · " + word)
                plain = escape(raw.get(word) or "No plain lookup result")
                parts.append(f'<details><summary>{title}</summary><section>'
                             f'<article><small>Plain lookup</small><p dir="auto">{plain}</p></article>'
                             f'<article><small>Saved Anki answer · definitions only</small>'
                             f'<p dir="auto">{"<br>".join(lines)}</p></article></section></details>')
            for reason in ("ambiguous", "missing"):
                samples = result["samples"].get(reason, [])
                if samples:
                    parts.append(f'<details><summary>{escape(reason.title())} · blank definition examples</summary>')
                    for word in samples:
                        parts.append(f'<p><b>{escape(word)}</b> · Plain lookup returned {len(raw.get(word) or "")} characters.</p>')
                    parts.append('</details>')
            parts.extend(review_rows(result["review"]))
    if candidates:
        _, row, article = max(candidates, key=lambda x:x[0])
        parts.append(f'<h2>{escape(row["word"])}</h2>')
        if row["status"] != "aligned":
            parts.append('<p>These texts differ. Treat this example as unverified.</p>')
        parts.append('<section><article><small>Plain lookup</small><p dir="auto">' +
                     escape(row["raw"] or "No text returned") + '</p></article><article><small>XML fields in source order</small><dl>')
        for f in article.fragments:
            if f.text.strip():
                parts.append(f'<dt>{escape(PARTS[f.part])}</dt><dd dir="auto">{escape(f.text.strip())}</dd>')
        parts.append('</dl></article></section>')
    return "".join(parts)


def main():
    run = json.loads((OUT / "anki.json").read_text())
    if len(run["choices"]) != 124 or run["package"] != sha256(Path("dist/mmdl-fields.ankiaddon").read_bytes()).hexdigest():
        raise ValueError("Incomplete Anki run or different archive")
    totals = sum((Counter(r["counts"]) for r in run["choices"].values()), Counter())
    names = sorted(SOURCES, key=str.casefold)
    names.insert(0, names.pop(next(i for i,n in enumerate(names) if SOURCES[n][0].endswith("OxfordSpanish"))))
    html = [HEAD, f'<p>{totals["filled"]:,} definition fields filled in {totals["total"]:,} checks across '
            f'{len(run["choices"])} language choices. The same inputs occur across dictionaries. Counts measure availability. '
            'Expand a definition to see the saved answer. An arrow marks a linked entry, which may have a different meaning. The field breakdown uses a separate layout sample.</p><nav><select aria-label="Dictionary">']
    html.extend('<option>' + escape(name) + '</option>' for name in names)
    html.append('</select></nav>')
    for i, name in enumerate(names):
        bundle = SOURCES[name][0]
        audit = json.loads((OUT / (bundle + ".json")).read_text())
        file = OUT / "replay" / (bundle + ".json")
        html.append('<main' + (' hidden' if i else '') + '>')
        html.append(panel(bundle, name, audit, json.loads(file.read_text()) if file.exists() else None, run["choices"]))
        html.append('</main>')
    html.append("""<script>document.querySelector('select').onchange=function(){
    document.querySelectorAll('main').forEach((m,i)=>m.hidden=i!==this.selectedIndex);scrollTo(0,0)}</script>""")
    (OUT / "review.html").write_text("".join(html))
    print(len(names), totals)


if __name__ == "__main__":
    main()
