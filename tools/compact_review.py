"""Build a local, human-reviewed Chinese → English Anki export prototype."""
import argparse
from collections import Counter
from html import escape
import json
from pathlib import Path
import re

from structured import extract
from tools.context_lab import BUNDLE, DEST, local_index
from tools.language_lists import FOLDER


def senses(root):
    article = extract(root, BUNDLE)
    if article.issues:
        return []
    reading = " / ".join(article.values("pronunciation"))
    result = []
    for scope, kind in article.groups.items():
        if kind != "semb":
            continue
        pos = [f.text.strip() for f in article.fragments
               if f.part == "pos" and scope[:len(f.scope)] == f.scope and f.text.strip()]
        fragments = [f for f in article.fragments if f.scope == scope and f.text.strip()]
        meanings = [f.text.strip() for f in fragments if f.part == "definitions" and not f.example]
        usage = False
        if not meanings:
            # Explicit functional explanations for Chinese particles.
            meanings = [f.text.strip() for f in fragments if f.part == "labels" and not f.example
                        and re.match(r"^\[used (?:to|for|in|at|before|after|with|as|when|between)\b", f.text.strip(), re.I)]
            usage = True
        if not meanings:
            continue
        examples = []
        for number in dict.fromkeys(f.example for f in fragments if f.example):
            source = [f.text.strip() for f in fragments if f.example == number and f.part == "examples"]
            target = [f.text.strip() for f in fragments if f.example == number and f.part == "example_translation"]
            if len(source) == len(target) == 1:
                examples.append((source[0], target[0]))
        # Preserve complete strings and the source order of translations.
        pair = min(examples, key=lambda ab: sum(map(len, ab)), default=None)
        result.append(dict(reading=reading, pos=" / ".join(dict.fromkeys(pos)),
                           meaning=" · ".join(meanings[:2]), example=pair, usage=usage,
                           extra=meanings[2:]))
    return result


def build(words):
    index = local_index()
    cards, skipped = [], []
    counts = Counter()
    for word in dict.fromkeys(words):
        roots = index.read(index.titles.get(word), "zh-en")
        options = []
        for root in roots:
            rows = senses(root)
            if rows:
                options.extend(rows)
                counts["articles"] += 1
        if not options:
            skipped.append(word)
            continue
        cards.append(dict(word=word, options=options))
        counts["available"] += 1
        counts["multiple"] += len(options) > 1
        counts["one"] += len(options) == 1
        counts["with_example"] += any(s["example"] for s in options)
        counts["usage_only"] += all(s["usage"] for s in options)
        counts["readings"] += len({s["reading"] for s in options}) > 1
    counts["skipped"] = len(skipped)
    return dict(cards=cards, skipped=skipped, counts=counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--words", type=Path, help="UTF-8 text, one simplified Chinese word per line")
    args = parser.parse_args()
    if args.words:
        words = [s.strip() for s in args.words.read_text(encoding="utf-8-sig").splitlines() if s.strip()]
    else:
        words = [r["query"] for r in map(json.loads,(FOLDER/"frequency_zh_cn.jsonl").read_text().splitlines())]
    data = build(words)
    DEST.mkdir(exist_ok=True, parents=True)
    template = Path(__file__).with_name("compact_review.html").read_text()
    payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    output = DEST / ("custom.html" if args.words else "compact.html")
    output.write_text(template.replace("/*DATA*/", payload))
    print(output, data["counts"])


if __name__ == "__main__":
    main()
