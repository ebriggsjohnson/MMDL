"""Development-only challenge: predict dictionary title, not meaning within an article."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from dictionary_body import NS, records
from dictionary_sources import route
from structured import extract
from structured_lookup import Index, compact, displayed_keys
from tools.universal_audit import OUT

DEST = OUT / "context"
BUNDLE = "com.apple.dictionary.zh_CN-en.OCD"
CHALLENGE = Path("tests/fixtures/context_pairs.json")
TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)?")


def local_index():
    item, = [d for d in json.loads(Path('datasets/inventory.json').read_text())['dictionaries']
             if d["id"] == BUNDLE and d["version"] == "1.1"]
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    return Index(body, BUNDLE)


def capture(words):
    from dict_lookup import MacOSDictionary
    db = MacOSDictionary()
    db.select_dictionary("牛津英汉汉英词典")
    assert db.get_selected_dictionary() == "牛津英汉汉英词典"
    return {w: db.lookup(w) for w in sorted(words)}


def load_lookups(words, *, capture_missing=False):
    """Keep prior captures, but only score words in the current fixture."""
    path = DEST / "raw.json"
    raw = json.loads(path.read_text()) if path.exists() else {}
    missing = words - raw.keys()
    if missing:
        if not capture_missing:
            raise SystemExit("Missing context lookups. Run python3 -m tools.context_lab --capture")
        raw.update(capture(missing))
        DEST.mkdir(exist_ok=True, parents=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(raw, ensure_ascii=False))
        temp.replace(path)
    return {word: raw[word] for word in sorted(words)}


def candidates(index, word, raw):
    first, status = index.resolve(word, "en-zh", raw)
    offsets = {p for key in {word, *displayed_keys(raw or "", BUNDLE)}
               for p in index.titles.get(key, ())}
    matched = [r for r in index.read(sorted(offsets), "en-zh")
               if raw and compact(extract(r, BUNDLE).visible()) == compact(raw)]
    live = matched[0] if len(matched) == 1 else None
    results = {}
    for r in (first, live):
        if r is not None:
            a = extract(r, BUNDLE)
            if not a.issues:
                results[r.get(NS+"title")] = dict(examples=a.values("examples"),
                    pos=a.values("pos"), gloss=a.values("definitions")[:4])
    return results, first.get(NS+"title") if first is not None else None, live.get(NS+"title") if live is not None else None


def coarse(tags):
    labels = set()
    for tag in tags:
        if re.search(r"\bverb\b", tag):
            labels.add("verb")
        elif re.search(r"\b(noun|adjective|adverb|preposition|conjunction)\b", tag):
            labels.add("other")
    return labels


def features(text, word):
    tokens = TOKEN.findall(text.lower())
    if tokens.count(word) != 1:
        return []
    i = tokens.index(word)
    window = ["^", "^"] + tokens + ["$", "$"]
    return [str(k)+":"+window[i+2+k] for k in (-2,-1,1,2)]


def train(index, exclude):
    """Estimate adjacent-word likelihoods from unambiguous dictionary headwords."""
    stats = defaultdict(Counter)
    with index.body.open("rb") as f:
        for xml in records(f):
            root = ET.fromstring(xml)
            title = root.get(NS+"title","")
            if (route(BUNDLE,root.get("id","")) != "en-zh" or not re.fullmatch("[a-z]+",title)
                    or title in exclude or b'class="ex"' not in xml):
                continue
            a = extract(root,BUNDLE)
            labels = coarse(a.values("pos"))
            if len(labels) != 1 or a.issues:
                continue
            label, = labels
            for example in set(a.values("examples")):
                features_here = features(example, title)
                if features_here:
                    stats[label].update(features_here)
                    stats[label]["total"] += 1
    return stats


def predict(word, sentence, choices, stats):
    import math
    f = features(sentence,word)
    votes = {}
    for title, obj in choices.items():
        labels = coarse(obj["pos"])
        if len(labels) != 1:
            return None
        votes[next(iter(labels))] = title
    if not f or len(votes) != 2:
        return None
    score = 0
    for feature in f:
        v,n = stats["verb"], stats["other"]
        if v[feature]+n[feature] >= 5:
            score += math.log((v[feature]+1)*n["total"]/((n[feature]+1)*v["total"]))
    if abs(score) < 0.5:
        return None
    return votes["verb" if score > 0 else "other"]


def run(*, capture_missing=False):
    from tools.context_ranker import rank
    cases = json.loads(CHALLENGE.read_text())
    raw = load_lookups({case["word"] for case in cases}, capture_missing=capture_missing)
    idx = local_index()
    catalog = {w: candidates(idx,w,text) for w,text in raw.items()}
    excluded = set(raw).union(*(set(x[0]) for x in catalog.values()))
    stats = train(idx,excluded)
    print({k:v["total"] for k,v in stats.items()})
    scored, totals = [], defaultdict(Counter)
    for item in cases:
        w, s = item["word"],item["sentence"]
        c, d, live = catalog[w]
        retrieval = rank(w, s, {k:v["examples"] for k,v in c.items()})
        model = predict(w,s,c,stats)
        guesses = dict(direct=d, live=live, retrieval=retrieval, classifier=model,
                       retrieval_default=retrieval or d, classifier_default=model or d)
        gold = item["lemma"]
        for name, guess in guesses.items():
            if item["ambiguous"]:
                totals[name]["ambiguous_attempts"] += guess is not None
                continue
            outcome = "abstain" if guess is None else "correct" if guess == gold else "wrong"
            totals[name][outcome] += 1
            if len(c)==2 and gold in c:
                totals[name]["two_candidates_"+outcome] += 1
        scored.append(dict(**item,predictions=guesses,available=gold in c))
    report = dict(totals=totals, rows=scored, catalog=catalog,
                  training={k:v["total"] for k,v in stats.items()},
                  hashes={str(p):sha256(p.read_bytes()).hexdigest() for p in
                          (CHALLENGE, Path(__file__), Path("tools/context_ranker.py"))})
    (DEST/"scores.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("gold available",sum(r["available"] for r in scored if not r["ambiguous"]))
    for k,v in totals.items():
        print(k,dict(v))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true", help="Look up missing words on this Mac")
    run(capture_missing=parser.parse_args().capture)
