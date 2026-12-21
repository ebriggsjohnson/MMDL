"""Compare every ambiguous Punjabi and PONS alternate against local text."""
import json
from collections import Counter
from pathlib import Path

from tools.alternate_keys import PONS, PUNJABI
from tools.directions import OUT, route
from tools.evaluate import compact
from tools.index import session
from tools.probe_directions import visible


def compare_candidates(hits, raw):
    """Identify a displayed record, never infer the intended meaning."""
    if not raw or not raw.strip():
        return "miss", None
    text = compact(raw)
    matches = [node for _, node in hits if compact(visible(node)) == text]
    if len(matches) == 1:
        return "unique", matches[0]
    return ("ambiguous" if matches else "different"), None


def ambiguous_keys(index):
    for word, ident in index.db.execute("""
        SELECT word, min(id) FROM alternate JOIN records USING(n)
        WHERE kind != 'variant' GROUP BY word, substr(id,1,1) HAVING count(*) > 1 ORDER BY word
    """):
        direction = route(index.bundle, ident)
        hits = index.directional(word, direction)
        if len(hits) > 1 and hits[0][0] != "exact":
            yield word, direction, hits


def main():
    from dict_lookup import MacOSDictionary
    db = MacOSDictionary()
    sources = db.list_dictionary_details()
    inventory = json.loads(Path("datasets/inventory.json").read_text())
    for item in inventory["dictionaries"]:
        bundle = item["id"]
        if bundle not in (PUNJABI, PONS):
            continue
        source, = [d for d in sources if d.get("path") and Path(d["path"]).name == item["bundle"]]
        db.select_dictionary(source["name"])
        body = Path(source["path"]) / "Contents/Resources/Body.data"
        rows = []
        with session(body, OUT / (bundle + ".sqlite"), bundle, item["version"]) as index:
            for word, direction, hits in ambiguous_keys(index):
                raw = db.lookup(word)
                status, match = compare_candidates(hits, raw)
                rows.append(dict(word=word, direction=direction, kind=hits[0][0],
                                 ids=[root.get("id") for _, root in hits], raw=raw, status=status,
                                 matched=match.get("id") if match is not None else None))
        print(bundle, len(rows), Counter(r["status"] for r in rows), "nonfirst",
              sum(r["status"] == "unique" and r["ids"][0] != r["matched"] for r in rows))
        (OUT / (bundle + ".ambiguity.json")).write_text(json.dumps(rows, ensure_ascii=False))


if __name__ == "__main__":
    main()
