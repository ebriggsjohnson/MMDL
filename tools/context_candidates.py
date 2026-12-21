"""Post-challenge diagnostic. Keep competing homographs and explicit links separate."""
from collections import Counter
import json
from tools.context_lab import DEST, BUNDLE, NS, extract, local_index, sha256
from pathlib import Path


def main():
    report = json.loads((DEST / 'scores.json').read_text())
    for name, digest in report["hashes"].items():
        assert sha256(Path(name).read_bytes()).hexdigest() == digest
    index = local_index()
    expanded = {}
    for word, (initial, direct, live) in report["catalog"].items():
        choices = []
        for root in index.read(index.titles.get(word), "en-zh"):
            entry = extract(root, BUNDLE)
            if entry.issues:
                continue
            target = root
            if not entry.values("definitions"):
                target = index.follow(root, "en-zh")
                if target is None:
                    continue
            destination = extract(target, BUNDLE)
            if destination.issues or not destination.values("definitions"):
                continue
            choices.append(dict(title=target.get(NS+"title"),id=target.get("id"),
                                pos=entry.values("pos"), gloss=destination.values("definitions")[:3]))
        expanded[word] = choices
    counts = Counter()
    for row in report["rows"]:
        if row["ambiguous"]:
            continue
        word = row["word"]
        available = {item["title"] for item in expanded[word]}
        counts["initial"] += row["available"]
        counts["expanded"] += row["available"] or row["lemma"] in available
        counts["total"] += 1
    print(counts)
    (DEST / "expanded.json").write_text(json.dumps(dict(counts=counts,choices=expanded),
                                                   ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
