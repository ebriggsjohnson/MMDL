"""Local visuals from saved Anki notes plus the earliest Chinese formatter."""
from html import escape
import json
from pathlib import Path
from hashlib import sha256

from tools.formatted_anki import ARCHIVE, DEST, FOLDER, source
from formatted_entry import formatted_entry

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>MMDL · Complete entries</title><style>
*{box-sizing:border-box}body{margin:0 auto;padding:24px;max-width:1150px;background:#f2f4f6;color:#182f40;font:16px/1.5 system-ui}
header{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}h1{font-size:26px;letter-spacing:-.6px;margin:0}
button,select{font:inherit;color:inherit;background:white;border:1px solid #ccd7de;border-radius:8px;padding:9px;cursor:pointer;max-width:100%}
button.active{background:#153f59;color:white;border-color:#153f59}nav{display:flex;gap:6px;margin:18px 0;flex-wrap:wrap}
section{display:grid;grid-template-columns:1fr 1fr;gap:18px;align-items:start}
article{background:white;border-radius:15px;padding:24px;min-width:0;border:1px solid #dfe6ea;overflow-wrap:anywhere}
aside{color:#456374;font-size:14px;margin:12px 0 16px}h2{font-size:25px;margin:0 0 14px;border-bottom:1px solid #e4e9ec;padding-bottom:10px}
small{font-size:12px;font-weight:650;letter-spacing:1px;color:#50748a}p{margin:10px 0}
.raw{white-space:pre-wrap;line-height:1.48}summary{cursor:pointer}
@media(max-width:730px){body{padding:14px}section{grid-template-columns:1fr}article{padding:18px}}
</style><header><h1>Dictionary cards</h1><select aria-label="Choose an entry">"""


def main():
    from datasets.formatted.original.formatter import format_macos_entry as original
    from formatter import format_macos_entry as current
    run = json.loads((DEST/"run.json").read_text())
    assert run["package"] == sha256(ARCHIVE.read_bytes()).hexdigest()
    assert all(not any(v[k] for k in ("lost","changed","errors")) for v in run["routes"].values())
    cases = []
    def add(code, word=None):
        rows = list(map(json.loads,(DEST/f"frequency_{code}.jsonl").read_text().splitlines()))
        if not rows:
            return
        if word:
            r = next(r for r in rows if r["word"]==word)
        else:
            r = min(rows, key=lambda r:(not r["raw"].startswith(r["query"]),abs(len(r["raw"])-280)))
        cases.append((code, r["word"], r["dict_name"], r["raw"], r["output"], None))

    add("fr","tu")
    add("es","dónde")
    add("zh_cn","喜欢")
    add("fr","temps")
    add("es","tener")
    path = next(Path("datasets/frequency").glob("*xiandai*pos.jsonl"))
    for w in ("可以","爱","我们","高兴"):
        r = next((r for r in map(json.loads,path.read_text().splitlines()) if r["query"]==w),None)
        if not r:
            continue
        parts = {"pos","definitions","examples"}
        old = original(w,r["raw"],parts)
        cases.append(("original",w,r["dict_name"],r["raw"],current(w,r["raw"],parts),old))
    for k in sorted(run["routes"]):
        if k.startswith("frequency_") and k[10:] not in ("fr","es","zh_cn"):
            add(k[10:])
    options, panels = [], []
    for i,(code,w,name,raw,answer,old) in enumerate(cases):
        word = escape(w)
        label = ("Original Chinese" if old else code.upper())+" · "+word
        if "<details>" in answer:
            label += " · long"
        options.append("<option>"+label+"</option>")
        if old:
            left, right = "Original Chinese preset", "Current Chinese preset"
            compare = old
        else:
            assert source(answer) == raw
            left, right = "Plain whole entry", "Formatted entry"
            compare = '<div class="raw" dir="auto">'+escape(raw)+'</div>'
        note = "Same lookup, same selection of fields." if old else "Complete lookup. Long answers expand on the card."
        panel = f'<main{"" if i==0 else " hidden"}><aside>{escape(name)} · {len(raw):,} characters · {note}</aside><section>'
        for title,body in ((right,answer),(left,compare)):
            panel += f'<article><small>{title.upper()}</small><h2>{word}</h2>{body}</article>'
        panel += '</section>'
        if old:
            panel += '<article><small>FORMATTED ENTRY · ALL TEXT</small>'+formatted_entry(w,raw)+'</article>'
        panels.append(panel+'</main>')
    nav = "".join(f'<button data-index="{i}">{title}</button>' for i,title in enumerate(
        ["French","Spanish","Chinese","Long French","Long Spanish","Original Chinese"]))
    script = """<script>
const select=document.querySelector('select');
function show(i){select.selectedIndex=i;document.querySelectorAll('main').forEach((p,n)=>p.hidden=i!==n);
document.querySelectorAll('button').forEach(b=>b.classList.toggle('active',Number(b.dataset.index)===i))}
select.onchange=()=>show(select.selectedIndex);
document.querySelectorAll('button').forEach(b=>b.onclick=()=>show(Number(b.dataset.index)));show(0);
</script>"""
    (DEST/"cards.html").write_text(PAGE+"".join(options)+"</select></header><nav>"+nav+"</nav>"+"".join(panels)+script)
    print(len(cases),"comparisons")


if __name__ == "__main__":
    main()
