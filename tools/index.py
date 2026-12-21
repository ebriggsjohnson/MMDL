"""Development-only SQLite pointers into local Body.data files."""
import hashlib
import json
import sqlite3
import struct
import tempfile
import zlib
from contextlib import closing, contextmanager
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.alternate_keys import PUNJABI, SUPPORTED, alternate_keys, secondary_keys
from tools.body import NS, blocks, entries, entry_at, read_block
from tools.directions import route

SCHEMA = 1
ALTERNATE_SCHEMA = 3


def identity(body, bundle, version):
    digest = hashlib.sha256()
    with body.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    # Other indexes have no alternate-key table and remain compatible.
    schema = ALTERNATE_SCHEMA if bundle in SUPPORTED else SCHEMA
    if bundle == PUNJABI:
        schema = 4
    return json.dumps([schema, bundle, version, digest.hexdigest()])


def forms(root):
    stack = [root]
    while stack:
        node = stack.pop()
        if node.get("hidden") in ("true", "1", "hidden"):
            continue
        if "inf" in node.get("class", "").split():
            value = "".join(node.itertext()).strip()
            if value:
                yield value
        stack.extend(node)


def build(body, target, bundle, version):
    target.parent.mkdir(parents=True, exist_ok=True)
    key = identity(body, bundle, version)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        temp = Path(folder) / "index.sqlite"
        with closing(sqlite3.connect(temp)) as db, body.open("rb") as stream:
            db.executescript("""
                CREATE TABLE meta(identity TEXT);
                CREATE TABLE records(n INTEGER PRIMARY KEY, id TEXT, title TEXT,
                                     block INTEGER, pos INTEGER, article INTEGER);
                CREATE TABLE aliases(word TEXT, n INTEGER);
            """)
            if bundle in SUPPORTED:
                db.execute("CREATE TABLE alternate(word TEXT, n INTEGER, kind TEXT)")
            db.execute("INSERT INTO meta VALUES (?)", (key,))
            n = 0
            for block, data in blocks(stream):
                for pos, xml in entries(data):
                    root = ET.fromstring(xml)
                    title = root.get(NS + "title", "")
                    article = root.find("{http://www.w3.org/1999/xhtml}html") is not None
                    n += 1
                    db.execute("INSERT INTO records VALUES (?,?,?,?,?,?)",
                               (n, root.get("id"), title, block, pos, article))
                    if bundle in SUPPORTED and not article:
                        db.executemany("INSERT INTO alternate VALUES (?,?,?)",
                                       ((word, n, kind) for word, kind in
                                        (alternate_keys(bundle, root) | secondary_keys(bundle, root)).items()))
                    if title and not article and b"inf" in xml:
                        db.executemany("INSERT INTO aliases VALUES (?,?)",
                                       ((word, n) for word in set(forms(root)) - {title}))
            if bundle in SUPPORTED:
                db.execute("CREATE INDEX alternate_words ON alternate(word, n)")
            if not n or identity(body, bundle, version) != key:
                raise ValueError("Empty or changed dictionary")
            db.executescript("""
                CREATE INDEX titles ON records(title);
                CREATE INDEX ids ON records(id);
                CREATE INDEX words ON aliases(word);
            """)
        temp.replace(target)


@contextmanager
def session(body, target, bundle, version):
    """Open one read-only worker session per batch. Never build during lookup."""
    with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("SELECT identity FROM meta").fetchone() != (identity(body, bundle, version),):
            raise ValueError("Stale dictionary index")
        with body.open("rb") as stream:
            yield Index(db, stream, body.stat().st_size, bundle)


class Index:
    def __init__(self, db, stream, size, bundle):
        self.bundle = bundle
        self.db, self.stream, self.size = db, stream, size

    def exact(self, word, direction):
        """All exact homographs for one direction. No reverse or inferred matches."""
        if not word or not direction or direction == "unknown":
            return []
        hits = []
        for ident, block, pos in self.db.execute(
                "SELECT id, block, pos FROM records WHERE title=? AND article=0 ORDER BY n",
                (word,)):
            if route(self.bundle, ident or "") != direction:
                continue
            root = self.read(block, pos)
            if root.get("id") == ident and root.get(NS + "title") == word:
                hits.append(root)
        return hits

    def directional(self, word, direction, *, include_secondary=False):
        """Prefer exact titles. Otherwise return all verified alternate-key candidates."""
        hits = self.exact(word, direction)
        if (hits and not include_secondary) or self.bundle not in SUPPORTED or not word or direction == "unknown":
            return [("exact", root) for root in hits]
        result = [("exact", root) for root in hits]
        rows = self.db.execute("""
            SELECT kind, id, block, pos FROM alternate JOIN records USING(n)
            WHERE word=? ORDER BY (kind='variant'), n
        """, (word,))
        for kind, ident, block, pos in rows:
            if route(self.bundle, ident or "") != direction:
                continue
            if kind == "variant" and not include_secondary:
                continue
            root = self.read(block, pos)
            keys = secondary_keys if kind == "variant" else alternate_keys
            if root.get("id") == ident and keys(self.bundle, root).get(word) == kind:
                result.append((kind, root))
        return result

    def read(self, block, pos):
        self.stream.seek(block)
        xml, _ = entry_at(read_block(self.stream, self.size), pos)
        return ET.fromstring(xml)

    def find(self, word, *, by_id=False):
        """Return source-ordered XML candidates, keeping exact hits first."""
        if not word:
            return []
        if by_id:
            rows = self.db.execute("SELECT 'id', block, pos FROM records WHERE id=? ORDER BY n",
                                   (word,))
        else:
            rows = self.db.execute("""
                SELECT 'exact' kind, block, pos, n FROM records WHERE title=? AND article=0
                UNION ALL
                SELECT 'inflection', block, pos, n FROM aliases JOIN records USING(n)
                WHERE word=? ORDER BY kind, n
            """, (word, word))
        result = []
        for kind, block, pos, *_ in rows:
            result.append((kind, self.read(block, pos)))
        return result


@contextmanager
def lookup_batch(body, target, bundle, version, fallback):
    """Yield a lookup returning XML candidates or the existing text lookup."""
    errors = (OSError, ValueError, sqlite3.Error, struct.error, zlib.error, ET.ParseError)
    from contextlib import ExitStack
    with ExitStack() as stack:
        try:
            index = stack.enter_context(session(body, target, bundle, version))
        except errors:
            yield fallback
            return

        def lookup(word):
            try:
                matches = index.find(word)
            except errors:
                matches = []
            return matches or fallback(word)

        yield lookup
