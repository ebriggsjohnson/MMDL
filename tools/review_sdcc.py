"""Offline comparison of field boundaries on SDCC development data."""
import json
from collections import Counter
from dataclasses import asdict
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

from entry_parser import parse_entry
from formatter import render_entry
from profiles import CHINESE_SAMPLE
from tools.evaluate import reference
from tools.sdcc import candidate, select_candidate

STYLE = """
<meta charset="utf-8"><title>SDCC field review</title>
<style>
body{font:17px/1.5 system-ui;background:#f3f5f7;color:#172631;margin:24px auto;max-width:1160px}
article{background:white;border-radius:12px;padding:18px;margin:16px 0;break-inside:avoid}
h1,h2,p{margin:0 0 10px}h2{font-size:22px}small{color:#685b48}
section{display:grid;grid-template-columns:1fr 1fr;gap:20px}
header{color:#046860;font-weight:bold}main{padding:6px 0;border-top:1px solid #dce2e5}
label{display:block;color:#556575;font-size:13px}p{background:#f5f6fa;padding:10px}
@media(max-width:700px){section{grid-template-columns:1fr}body{margin:10px}}
</style><h1>SDCC · Field review</h1>
"""


def panel(title, entry):
    html = f"<div><header>{title}</header>"
    for key, label in [("homograph", "Homograph"), ("variants", "Variants"), ("register", "Register"),
                       ("grammar", "Grammar"), ("shared_pos", "Shared part of speech"),
                       ("copyright", "Copyright"), ("gloss", "Gloss"), ("origin", "Origin"), ("alternate_form", "Alternate form"),
                       ("cross_reference", "Cross-reference")]:
        if key in entry.sections:
            html += f"<main><label>{label}</label>{escape(entry.sections[key])}</main>"
    if not entry.senses and getattr(entry, "subentries", []):
        html += "<main><label>Headword reading</label>" + escape(entry.pronunciation) + "</main>"
        return html + "".join(panel("Compound · " + escape(c.headword + " " + c.pos), c)
                              for c in entry.subentries) + "</div>"
    for label, parts in [("Combined", {"pinyin", "pos", "definitions", "examples", "usage_notes"}),
                         ("Definitions only", {"definitions"}), ("Examples only", {"examples"})]:
        formatted = render_entry(entry, parts, CHINESE_SAMPLE)
        html += f"<main><label>{label}</label>{formatted or '—'}</main>"
    for index, sense in enumerate(entry.senses, 1):
        for sub in getattr(sense, "subsenses", []):
            html += f"<main><label>Sense {index} · {escape(sub.number)} {escape(sub.pos)}</label>"
            html += escape(sub.definition) + "<br>" + escape(" | ".join(sub.examples)) + "</main>"
        for child in getattr(sense, "subentries", []):
            html += panel(f"Sense {index} · " + escape(child.headword + " " + child.pos), child)
        for key, label in [("origin", "origin"), ("alternate_form", "alternate form")]:
            value = getattr(sense, key, "")
            if value:
                html += f"<main><label>Sense {index} {label}</label>{escape(value)}</main>"
        link = getattr(sense, "cross_reference", "")
        if link:
            html += f"<main><label>Sense {index} cross-reference</label>{escape(link)}</main>"
    for child in getattr(entry, "subentries", []):
        html += panel("Compound · " + escape(child.headword + " " + child.pos), child)
    return html + "</div>"


def flagged_review(folder):
    path = folder / "sdcc_flag_lookups.json"
    if not path.exists():
        return
    counts = Counter()
    pages = []
    for row in json.loads(path.read_text()):
        root = ET.fromstring(row["xml"])
        entry, issues = candidate(root, row["raw"])
        state = "matched" if entry else "different lookup" if issues == ["lookup mismatch"] else "deferred"
        counts[state] += 1
        if entry:
            detail = panel("XML candidate", entry)
        else:
            detail = escape(" · ".join(issues))
        title = escape(row["word"] or "Untitled")
        raw = escape(row["raw"] or "No lookup")
        pages.append(f'<article><h2>{title} · {state}</h2><section><p>{raw}</p>'
                     f'<div>{detail}</div></section></article>')
    (folder / "sdcc_flags.html").write_text(STYLE + "".join(pages))
    print("Flagged records", counts)


def main():
    data = json.loads(Path("datasets/xiandai/dev.json").read_text())
    pages = []
    counts = Counter()
    for row in data["entries"]:
        word, raw = row["word"], row["raw"]
        old = parse_entry(word, raw, CHINESE_SAMPLE)
        new, issues = candidate(ET.fromstring(row["xml"]), raw)
        expected = reference(row) if raw else None
        if expected:
            counts["aligned"] += 1
            counts["text_exact"] += asdict(old) == expected
            counts["xml_exact"] += bool(new and asdict(new) == expected)
        if issues:
            counts["deferred"] += 1
            status = "Needs review"
            right = "<div>XML deferred<br>" + escape(" · ".join(issues)) + "</div>"
        else:
            status = "Fields differ" if old != new else "Fields agree"
            right = panel("XML candidate", new)
        article = (f"<article><h2>{escape(word)} · <small>{status}</small></h2>"
                   f"<p>{escape(raw or 'No lookup')}</p><section>"
                   + panel("Current add-on", old) + right + "</section></article>")
        pages.append((status, article))
    folder = Path("datasets/step5")
    folder.mkdir(exist_ok=True, parents=True)
    order = ["Fields differ", "Needs review", "Fields agree"]
    pages.sort(key=lambda pair: order.index(pair[0]))
    (folder / "review.html").write_text(STYLE + "".join(page for _, page in pages))
    duplicates = folder / "duplicates.jsonl"
    if duplicates.exists():
        previews = []
        with duplicates.open() as stream:
            for row in map(json.loads, stream):
                raw = row["raw"]
                entry, _ = select_candidate((ET.fromstring(x) for x in row["entries"]), raw)
                if not entry or not (getattr(entry, "subentries", []) or
                                     any(getattr(s, "subentries", []) for s in entry.senses)):
                    continue
                old = parse_entry(row["word"], raw, CHINESE_SAMPLE)
                previews.append(f"<article><p>{escape(raw)}</p><section>"
                                + panel("Current add-on", old) + panel("XML candidate", entry)
                                + "</section></article>")
        (folder / "compound_preview.html").write_text(STYLE + "".join(previews))
        counts["compound_previews"] = len(previews)
    flagged_review(folder)
    print(counts)


if __name__ == "__main__":
    main()
