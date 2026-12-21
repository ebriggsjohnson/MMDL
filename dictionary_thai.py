"""Resolve explicit variants and derivatives of verified dictionary articles."""
from copy import deepcopy
import re
from unicodedata import normalize

if __package__:
    from .structured import HIDDEN, extract
else:
    from structured import HIDDEN, extract

BUNDLE = "com.apple.dictionary.th-en.oup"


def _compact(value):
    return normalize("NFC", "".join(value.split()))


def _children(node, *roles):
    if not roles:
        yield node
        return
    for child in node:
        if child.get("hidden") not in HIDDEN and child.get("class", "").partition(" ")[0] == roles[0]:
            yield from _children(child, *roles[1:])


def resolve_thai(index, word, direction, raw):
    """Require a unique live parent and a unique explicit spelling within it."""
    if index.bundle != BUNDLE or direction != "th-en" or not raw or not word.strip():
        return None
    # A homograph number may touch the title directly, e.g. a Thai word + "2".
    first = re.match(r"[ก-๎]+-?", normalize("NFC", raw.lstrip()))
    if not first:
        return None
    offsets = index.titles.get(first.group())
    if not offsets:
        return None
    visible = _compact(raw)
    parents = []
    for root in index.read(offsets, direction):
        article = extract(root, BUNDLE)
        if _compact(article.visible()) == visible:
            if article.issues:
                return None
            parents.append(root)
    if len(parents) != 1:
        return None
    return explicit_form(parents[0], word)


def explicit_form(parent, word, *, korean=False):
    """Project one explicitly named form. Caller verifies direction and live text."""
    query = normalize("NFC", word.strip())

    def matches(node):
        return not len(node) and normalize("NFC", (node.text or "").strip()) == query

    candidates = [parent for hv in _children(parent, "hwg", "hvg", "hv") if matches(hv)]
    sections = list(_children(parent, "drvb", "drvsec"))
    if korean:
        sections.extend(_children(parent, "gramb", "semb", "drvsec"))
    for section in sections:
        candidates.extend(section for drv in _children(section, "drvg", "drv") if matches(drv))
    if len(candidates) != 1:
        return None
    if candidates[0] is parent:
        return parent

    # Project only this derivative as a standalone entry.
    result = deepcopy(candidates[0])
    result.tail = None
    for drv in _children(result, "drvg", "drv"):
        if matches(drv):
            drv.set("class", "hw")
    for variant in _children(result, "drvg", "dvg", "dv"):
        variant.set("class", "hv")
    return result
