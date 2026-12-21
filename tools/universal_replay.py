"""Check retrieval, partial coverage and alignment on saved frequency captures."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from dictionary_sources import SOURCES, route
from structured_lookup import Index, compact, displayed_keys, key, NS
from structured import extract, render
from tools.language_lists import FOLDER
from tools.trace_layouts import projections
from tools.universal_audit import OUT


def direction(code, sides):
    if not sides:
        return ""
    language = {"zh_cn": "zh", "zh_tw": "zh-Hant"}.get(code, code)
    side, = [s for s in sides if s.startswith(language+"-")]
    return side


def compare_source(index, word, side, raw, root, chosen):
    """Identify another article only by its entire visible text."""
    if not raw:
        return "xml_only"
    if compact(chosen) == compact(raw):
        return "aligned"
    if index.bundle in ("com.apple.dictionary.ja-en.WISDOM", "com.apple.dictionary.zh_TW.wn"):
        for kind, candidate in projections(index.bundle, root):
            if kind != "visible" and compact(candidate) == compact(raw):
                return kind
    titles = {key(word), *displayed_keys(raw, index.bundle)}
    if index.bundle == "com.apple.dictionary.ja.Daijirin":
        # A displayed kana reading may be indexed under one of the written forms.
        header, sep, _ = raw.partition("】")
        if sep and "【" in header:
            forms = header.split("【", 1)[1].replace("〈", "").replace("〉", "")
            titles.update(key(t.strip()) for t in forms.split("・"))
    offsets = {p for title in titles for table in (index.titles, index.aliases)
               for p in table.get(title, ())}
    matches = [r for r in index.read(sorted(offsets), "")
               if compact(extract(r, index.bundle).visible()) == compact(raw)]
    if len(matches) != 1:
        return "unverified"
    other = route(index.bundle, matches[0].get("id", ""))
    if side and other and other != "unknown" and other != side:
        return "opposite_direction"
    return "another_entry"


def replay(job):
    name, files, folder = job
    bundle, version, sides = SOURCES[name]
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + folder + "/Contents/Resources/Body.data")
    started = perf_counter()
    index = Index(body, bundle)
    elapsed = perf_counter() - started
    results = {}
    for code, filename in files:
        side = direction(code, sides)
        counts, samples = Counter(), defaultdict(list)
        review = []
        outputs = []
        for line in (FOLDER / filename).read_text().splitlines():
            r = json.loads(line)
            raw = r["raw"] or ""
            word = r["query"]
            root, status = index.resolve(word, side, raw)
            outputs.append("")
            counts["total"] += 1
            counts[status] += 1
            if raw:
                counts["live"] += 1
            if root is None:
                if raw:
                    counts["live_only"] += 1
                    if len(samples[status]) < 3:
                        samples[status].append(word)
                continue
            entry = extract(root, bundle)
            if entry.issues:
                counts["deferred"] += 1
                continue
            aligned = compact(entry.visible()) == compact(raw)
            if aligned:
                counts["aligned"] += 1
            elif len(samples["different"]) < 5:
                samples["different"].append([word, raw[:45], entry.visible()[:45]])
            parts = {f.part for f in entry.fragments if f.text.strip() and not f.incomplete}
            counts.update(parts)
            kind = status
            if "definitions" not in parts and "references" in parts:
                text, kind = index.lookup(word, side, raw, {"definitions"})
                if kind == "redirect" and text:
                    counts["redirect"] += 1
                    parts.add("definitions")
            if "definitions" in parts:
                outputs[-1] = text if kind == "redirect" else render(entry, {"definitions"})
                if not aligned or kind == "redirect":
                    comparison = ("subentry" if status == "derivative" else
                                  compare_source(index, word, side, raw, root, entry.visible()))
                    if not aligned:
                        counts["difference_" + comparison] += 1
                    target = index.follow(root, side) if kind == "redirect" else None
                    review.append(dict(word=word, status=status, comparison=comparison,
                                       title=root.get(NS+"title"), pos=entry.values("pos"),
                                       target=target.get(NS+"title") if target is not None else None,
                                       raw=raw[:120], source=entry.visible()[:120]))
                counts["usable"] += 1
                counts["same_article" if aligned else "different_article"] += 1
                if not raw:
                    counts["xml_only"] += 1
        results[filename] = dict(direction=side, counts=counts, samples=samples, review=review,
                                 digest=sha256(json.dumps(outputs).encode()).hexdigest())
    (OUT / "replay" / (bundle+".json")).write_text(json.dumps(
        dict(name=name, seconds=elapsed, results=results), ensure_ascii=False, indent=2))
    print(bundle, round(elapsed, 2), flush=True)


def main():
    (OUT / "replay").mkdir(exist_ok=True, parents=True)
    run = json.loads((FOLDER / "run.json").read_text())
    inventory = {d["id"]:d["bundle"] for d in json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]}
    jobs = defaultdict(list)
    for section in ("frequency", "pairs"):
        for k, row in run[section].items():
            code = next(c for c in run["frequency"] if k == c or k.startswith(c + "_"))
            jobs[row["name"]].append((code, section + "_" + k + ".jsonl"))
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(replay, [(n, f, inventory[SOURCES[n][0]]) for n, f in jobs.items()]))


if __name__ == "__main__":
    main()
