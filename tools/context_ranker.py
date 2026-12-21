"""Development-only nearest-example retrieval for English dictionary lookups."""
import math
import re
from collections import Counter


_GROUPS = {
    name: words.split()
    for name, words in {
        "det": "a an the this that these those some any my your her his our its their each every another",
        "subject": "i you he she we it they who",
        "object": "me him us them whom",
        "modal": "can could might may shall should will would must",
        "be": "am is are was were be been being",
        "have": "have had has",
        "do": "do does did",
        "prep": "with by from for in on at into through of about against across under over",
        "join": "and but or so if when while because",
        "inf": "to",
    }.items()
}
_CLASS = {word: name for name, words in _GROUPS.items() for word in words}


def _tokens(text):
    text = text.casefold().replace("’", "'")
    text = re.sub(r"n't\b", " not", text)
    return re.findall(r"[a-z]+(?:'[a-z]+)?|\d+", text)


def _family(token):
    forms = {token}
    for ending in ("ies", "ied", "ing", "ed", "es", "s"):
        if token.endswith(ending) and len(token) >= len(ending) + 2:
            base = token[:-len(ending)]
            forms.add(base)
            if ending in ("ied", "ies"):
                forms.add(base + "y")
            elif ending in ("ing", "ed"):
                forms.add(base + "e")
                if base[-1] == base[-2]:
                    forms.add(base[:-1])
    return forms


def _features(tokens, index):
    result = {}
    for delta in (-2, -1, 1, 2):
        pos = index + delta
        near = abs(delta) == 1
        if not 0 <= pos < len(tokens):
            if near:
                result["boundary", delta] = 0.50
            continue
        token = tokens[pos]
        group = _CLASS.get(token, "number" if token.isdigit() else None)
        result["word", delta, token] = 1.30 if near else 0.55
        if group:
            result["grammar", delta, group] = 1.35 if near else 0.55
    for pos, token in enumerate(tokens):
        if pos != index and token not in _CLASS:
            result["topic", token] = 1.15 / (1 + 0.1 * abs(index - pos))
    return result


def rank(word, sentence, candidates):
    """Compare target-centered context windows. Abstain on absent or weak evidence."""
    target = _tokens(word)
    tokens = _tokens(sentence)
    if len(target) != 1 or tokens.count(target[0]) != 1:
        return None
    query = _features(tokens, tokens.index(target[0]))
    if not query:
        return None
    vectors = {}
    counts = Counter()
    for title, examples in candidates.items():
        bases = {target[0], *_tokens(title)}
        windows = []
        for example in set(examples):
            seq = _tokens(example)
            for i, token in enumerate(seq):
                if _family(token) & bases:
                    windows.append((_features(seq, i), token == target[0]))
        if windows:
            vectors[title] = windows
            counts.update({feature for vector, _ in windows for feature in vector})
    if len(vectors) < 2:
        return None

    # Features shared across all candidate titles carry less evidence.
    weights = {f: 1 + math.log((len(vectors) + 1) / (counts[f] + 1)) for f in query}
    scores = []
    for title, windows in vectors.items():
        similarities = []
        for vector, exact in windows:
            overlap = sum(value * vector.get(f, 0) * weights[f] for f, value in query.items())
            norm = math.sqrt(4 + sum(v*v for v in vector.values()))
            similarities.append(overlap / norm * (1.12 if exact else 1))
        best = sorted(similarities, reverse=True)[:3]
        scores.append((best[0] + 0.15 * sum(best[1:]), title))
    scores.sort(reverse=True)
    first, second = scores[:2]
    if first[0] < 0.40 or second[0] >= first[0] * 0.85:
        return None
    return first[1]
