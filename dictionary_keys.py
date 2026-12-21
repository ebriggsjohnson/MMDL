"""Source-specific alternate spellings for the local lookup index."""
import re

if __package__:
    from .dictionary_body import NS
    from .dictionary_sources import route
else:
    from dictionary_body import NS
    from dictionary_sources import route

PUNJABI = "com.apple.dictionary.pa-en.oup"
PONS = "com.apple.dictionary.fr-de.oup"
WISDOM = "com.apple.dictionary.ja-en.WISDOM"
SUPPORTED = {PUNJABI, PONS, WISDOM}


def _visible(node):
    return node.get("hidden") not in ("true", "1", "hidden")


def alternate_keys(bundle, root):
    """Return alternate key -> provenance. Never guess case or remove accents."""
    title = root.get(NS + "title", "")
    side = route(bundle, root.get("id", ""))
    if not title or bundle not in SUPPORTED or side == "unknown" or not _visible(root):
        return {}
    heads = [node for group in root if "hwg" in group.get("class", "").split()
             and _visible(group) for node in group
             if "hw" in node.get("class", "").split() and _visible(node)]
    if bundle == PUNJABI:
        scripts = [node.get("script") for node in heads]
        if side != "pa-en" or scripts != ["gurmukhi", "shahmukhi"]:
            return {}
        words = [(node.text or "").strip() for node in heads]
        if not all(words) or " • ".join(words) != title:
            return {}
        return dict(zip(words, scripts))

    if len(heads) != 1:
        return {}
    normalized = heads[0].get("normalized", "").strip()
    if bundle == WISDOM:
        match = re.fullmatch(r"([^()]+)\(([^()]+)\)([^()]*)", title)
        if not match:
            return {}
        left, middle, right = match.groups()
        full, short = left + middle + right, " ".join((left + right).split())
        if side == "en-ja" and normalized != full:
            return {}
        if side == "ja-en" and not any(
                title == "".join(n.itertext()).strip() and _visible(n)
                and {"hw", "hv"}.intersection(n.get("class", "").split())
                for group in root if "hwg" in group.get("class", "").split() and _visible(group)
                for n in group.iter()):
            return {}
        return {full: "expanded", short: "short"}
    if not normalized or "|" in normalized:
        return {}
    if "[" not in normalized and "]" not in normalized:
        return {normalized: "normalized"} if normalized != title else {}
    # Paired plural markers must agree. Do not generate combinations independently.
    if bundle == PONS and side == "fr-de" and re.fullmatch(
            r"[^\[\]]+\[[xs]\] [^\[\]]+\[s\]", normalized):
        return {re.sub(r"\[[xs]\]", "", normalized): "paired",
                normalized.replace("[", "").replace("]", ""): "paired"}
    # Other multiple or malformed segments are deliberately left unresolved.
    match = re.fullmatch(r"([^\[\]]*)\[([^\[\]]+)\]([^\[\]]*)", normalized)
    if not match:
        return {}
    left, middle, right = match.groups()
    forms = (" ".join((left + part + right).split()) for part in ("", middle))
    return {word: "optional" for word in forms if word and word != title}


def secondary_keys(bundle, root):
    """Explicit Punjabi header variants, kept separate from paired headwords."""
    if bundle != PUNJABI:
        return {}
    primary = alternate_keys(bundle, root)
    if not primary:
        return {}
    result = {}
    for group in root:
        if not _visible(group) or "hwg" not in group.get("class", "").split():
            continue
        for sub in group:
            if not _visible(sub) or "hvg" not in sub.get("class", "").split():
                continue
            for node in sub:
                if (_visible(node) and "hv" in node.get("class", "").split()
                        and node.get("script") in ("gurmukhi", "shahmukhi")):
                    word = (node.text or "").strip()
                    if word and word not in primary:
                        result[word] = "variant"
    return result
