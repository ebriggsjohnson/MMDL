"""Opt-in offline XML lookup. Keep only pointers to installed dictionaries in memory."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from html import escape, unescape
from pathlib import Path
import plistlib
import re
from threading import Lock, current_thread, main_thread
from unicodedata import normalize
from xml.etree import ElementTree as ET

if __package__:
    from .dictionary_body import NS, blocks, entries, entry_at, read_block
    from .dictionary_keys import SUPPORTED, PUNJABI, PONS, alternate_keys, secondary_keys
    from .dictionary_sources import SOURCES, route
    from .dictionary_thai import explicit_form, resolve_thai
    from .dictionary_senses import linked_sense
    from .structured import extract, render, HIDDEN, EXAMPLES, SUBENTRIES
else:
    from dictionary_body import NS, blocks, entries, entry_at, read_block
    from dictionary_keys import SUPPORTED, PUNJABI, PONS, alternate_keys, secondary_keys
    from dictionary_sources import SOURCES, route
    from dictionary_thai import explicit_form, resolve_thai
    from dictionary_senses import linked_sense
    from structured import extract, render, HIDDEN, EXAMPLES, SUBENTRIES

TITLE = re.compile(rb' d:title="([^"]+)"')
LINKED_PARTS = {"definitions", "examples", "example_translation", "reading",
                "definition_reading", "example_reading"}
INDEX_CACHE_SIZE = 4
POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix="MMDL")
LOCK = Lock()


class Pending(Exception):
    """The first lookup is preparing a dictionary on a worker."""


def signature(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def key(word):
    return normalize("NFC", word)


def compact(text):
    return key("".join(text.split()))


def displayed_keys(raw, bundle):
    # Only generate candidates here. The full article must also match.
    words = raw.translate({c: None for c in range(0x202a, 0x202f)}).split()[:4]
    for end in range(1, len(words) + 1):
        title = key(" ".join(words[:end])).rstrip(",;")
        yield title
        yield title.lower()
        if bundle.endswith(".ro.oup"):
            yield key("".join(c for c in normalize("NFD", title.lower()) if c != "\u0301"))


def incompatible_reference(source, target, bundle, direction):
    """Keep contextual links in References when importing a gloss would mislead."""
    original = extract(source, bundle)
    tags = set(original.values("pos"))
    if not tags:
        return False
    if direction == "yue-en" and "bound form / character" in tags:
        return True
    if direction == "fr-en" and any("plural personal pronoun" in t for t in tags):
        return True
    if direction in ("en-nl", "en-hu", "en-sv") and any(
            n.get("class", "").split()[:1] == ["efg"] for n in source.iter()):
        return True
    if direction == "en-sv" and "sammandragning" in tags:
        return True
    # Limit conflicts to observed vocabularies. A participle can legitimately
    # point to a verb, and perfective/imperfective pairs have different tags.
    conflicts = {
        "es-en": ({"adjective"}, {"masculine noun", "feminine noun"}),
        "en-el": ({"adj"}, {"n"}),
        "ca-en": ({"verb intransitiu i verb copulatiu"}, {"nom masculí", "nom femení"}),
        "sv-en": ({"adverb", "verb"}, {"substantiv"}),
    }
    if direction not in conflicts:
        return False
    sources, destinations = conflicts[direction]
    if not tags <= sources:
        return False
    target_tags = set(extract(target, bundle).values("pos"))
    return bool(target_tags) and target_tags <= destinations


class Index:
    """Map titles to locations, keeping the actual articles on disk."""

    def __init__(self, body, bundle):
        self.body, self.bundle = body, bundle
        self.identity = signature(body)
        self.titles, self.aliases = {}, {}
        with body.open("rb") as stream:
            for block, data in blocks(stream):
                for pos, xml in entries(data):
                    match = TITLE.search(xml.split(b">", 1)[0])
                    if not match:
                        continue
                    title = key(unescape(match[1].decode()))
                    # One integer per hit saves memory across hundreds of thousands
                    # of titles. High bits locate the compressed block on disk.
                    # Low 32 bits locate the record inside the decompressed block.
                    offset = (block << 32) | pos
                    self.titles.setdefault(title, []).append(offset)
                    if bundle not in SUPPORTED:
                        continue
                    if bundle == PUNJABI and " • " not in title:
                        continue
                    if bundle not in (PUNJABI, PONS) and "(" not in title:
                        continue
                    root = ET.fromstring(xml)
                    for alias in alternate_keys(bundle, root) | secondary_keys(bundle, root):
                        self.aliases.setdefault(key(alias), []).append(offset)
        if self.identity != signature(body):
            raise ValueError("Dictionary changed during preparation")

    def read(self, offsets, direction):
        if not offsets:
            return []
        if self.identity != signature(self.body):
            raise ValueError("Dictionary changed")
        results = []
        with self.body.open("rb") as stream:
            for offset in offsets:
                stream.seek(offset >> 32)
                xml, _ = entry_at(read_block(stream, self.identity[2]), offset & 0xffffffff)
                root = ET.fromstring(xml)
                if root.find("{http://www.w3.org/1999/xhtml}html") is not None:
                    continue
                if direction and route(self.bundle, root.get("id", "")) != direction:
                    continue
                if root.get("hidden") not in HIDDEN:
                    results.append(root)
        return results

    def resolve(self, word, direction, raw):
        """Prefer a unique title. For ambiguous or inferred candidates require
        one complete match with the text returned by DictionaryServices.
        """
        exact = self.read(self.titles.get(key(word)), direction)
        aliases = self.read(self.aliases.get(key(word)), direction)
        candidates = exact + aliases
        if not candidates and raw:
            scoped = resolve_thai(self, word, direction, raw)
            if scoped is not None:
                return scoped, "derivative" if scoped.get("class", "").split()[:1] == ["drvsec"] else "variant"
            # A conjugation can return the full article for another spelling.
            # Only accept it if the entire displayed article matches.
            offsets = {pos for title in displayed_keys(raw, self.bundle)
                       for pos in self.titles.get(title, ())}
            candidates = self.read(sorted(offsets), direction)
        if not candidates:
            return None, "missing"
        if len(exact) == 1 and not aliases:
            return exact[0], "exact"
        if not exact and len(aliases) == 1:
            return aliases[0], "alternate"
        matches = [r for r in candidates if raw and
                   compact(extract(r, self.bundle).visible()) == compact(raw)]
        if len(matches) == 1:
            parent = matches[0]
            if (self.bundle == "com.apple.dictionary.ko-en.NewAce" and direction == "ko-en"
                    and not exact and not aliases and not extract(parent, self.bundle).issues):
                scoped = explicit_form(parent, word, korean=True)
                if scoped is not None and scoped is not parent:
                    return scoped, "derivative"
            return parent, "matched"
        return None, "ambiguous"

    def follow(self, root, direction):
        """Follow only a unique definition-level reference in the same dictionary."""
        links = set()

        def collect(node, path=(), definition=False):
            role = node.get("class", "").partition(" ")[0]
            if (node.get("hidden") in HIDDEN or role in EXAMPLES or role in SUBENTRIES
                    or role in ("ex", "cb", "drvb", "subEntryBlock", "note", "box")):
                return
            if role == "xrg":
                definition = bool(node.get(NS+"def")) or (
                    self.bundle == "com.apple.dictionary.ta-en.oup" and direction == "en-ta"
                    and path == ("entry", "hg", "hgSub1"))
            if node.tag == "a" and definition:
                links.add((node.get("href", ""), key(node.get("title", ""))))
            for child in node:
                collect(child, path + (role,), definition)

        collect(root)
        if len(links) != 1:
            return None
        href, title = links.pop()
        base, separator, fragment = href.partition("#")
        fields = base.split(":")
        if not title or len(fields) != 4 or fields[:2] != ["x-dictionary", "r"]:
            return None
        # The English side of the installed Marathi edition retains a sample
        # suffix in its own links. Resolve only against this local index.
        if fields[3] != self.bundle and not (
                self.bundle == "com.apple.dictionary.mr-en.oup" and direction == "en-mr"
                and fields[3] == self.bundle + ".sample"):
            return None
        offsets = set(self.titles.get(title, ()))
        if self.bundle == PUNJABI:
            offsets.update(self.aliases.get(title, ()))
        hits = [n for n in self.read(sorted(offsets), direction)
                if n.get("id") == fields[2] and n.get("id") != root.get("id")]
        if len(hits) != 1:
            return None
        target = hits[0]
        if separator:
            sense = linked_sense(target, fragment, self.bundle, direction)
            if sense is None:
                return None
            # Keep attribution but isolate the explicitly referenced section.
            section = ET.Element(target.tag, target.attrib)
            section.append(sense)
            return section
        if incompatible_reference(root, target, self.bundle, direction):
            return None
        return target

    def lookup(self, word, direction, raw, parts):
        root, status = self.resolve(word, direction, raw)
        if root is None:
            return "", status
        article = extract(root, self.bundle)
        if article.issues:
            return "", "unsupported"
        # Follow a link only when the current article lacks its own meaning.
        # The Oxford English–Chinese preset may save readings separately.
        # They must follow the same link as the definition.
        split_fields = self.bundle == "com.apple.dictionary.zh_CN-en.OCD" and direction == "en-zh"
        needs_target = "definitions" in parts or (split_fields and parts & LINKED_PARTS)
        if not needs_target or article.values("definitions") or not article.values("references"):
            return render(article, parts), status

        target = self.follow(root, direction)
        if target is None:
            return render(article, parts), status
        linked = extract(target, self.bundle)
        if linked.issues or not linked.values("definitions"):
            return render(article, parts), status

        # Keep headword, pronunciation and grammar from the original article.
        prefix = render(article, parts - LINKED_PARTS)
        body = render(linked, parts & LINKED_PARTS)
        if not body and "definitions" not in parts:
            return render(article, parts), status
        attribution = ""
        if "definitions" in parts:
            title = escape(target.get(NS + "title", ""))
            source = root.get(NS + "title", "")
            via = escape(source) + " " if source and key(source) != key(word) else ""
            attribution = f'<span class="mmdl-reference">{via}→ {title}</span>'
        return "<br>".join(filter(None, [prefix, attribution, body])), "redirect"


@lru_cache(maxsize=INDEX_CACHE_SIZE)
def _prepare(body, bundle, identity):
    # identity participates in the cache key so a replaced file gets a fresh index.
    return POOL.submit(Index, body, bundle)


def prepare(backend, name):
    bundle, version, _ = SOURCES[name]
    paths = getattr(backend, "_structured_paths", None)
    if paths is None:
        paths = backend._structured_paths = {
            d["name"]: Path(d["path"]) for d in backend.list_dictionary_details() if d.get("path")}
    folder = paths[name] / "Contents"
    with (folder / "Info.plist").open("rb") as stream:
        metadata = plistlib.load(stream)
    if (metadata.get("CFBundleIdentifier"), metadata.get("CFBundleShortVersionString")) != (bundle, version):
        raise ValueError("Unverified dictionary version")
    body = folder / "Resources/Body.data"
    with LOCK:
        return _prepare(body, bundle, signature(body))


def lookup(backend, name, word, parts, direction):
    _, _, sides = SOURCES[name]
    if (sides and direction not in sides) or (not sides and direction):
        return "", "direction"
    future = prepare(backend, name)
    # A bulk worker can wait. In the editor, yielding immediately keeps typing
    # responsive while preview schedules another attempt with its Qt timer.
    if not future.done() and current_thread() is main_thread():
        raise Pending()
    index = future.result()
    backend.select_dictionary(name)
    return index.lookup(word, direction, backend.lookup(word), parts)
