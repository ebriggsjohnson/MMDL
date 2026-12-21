"""Run the packaged editor hook on frequency samples in a disposable Anki collection."""
import argparse
from collections import Counter
from html import escape
import hashlib
import json
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
from unicodedata import normalize
from zipfile import ZipFile

from tools.frequency_lists import OUT

EN = "New Oxford American Dictionary"
ZH = "现代汉语规范词典"
LANGUAGES = {"fr": "French", "de": "German", "ja": "Japanese", "es": "Spanish",
             "ru": "Russian", "ko": "Korean", "zh_cn": "Chinese (Simplified)"}


def sample(path, count):
    words = []
    for rank, row in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        word = row.rsplit(maxsplit=1)[0] if row.strip() else ""
        if any(c.isalpha() for c in word):
            words.append((rank, word))
    for low, high in ((1, 500), (501, 5000), (5001, 10000)):
        pool = [(r, w) for r, w in words if low <= r <= high]
        for rank, word in sorted(random.Random(681 + low).sample(pool, count)):
            yield dict(word=word, rank=rank, band=f"{low}-{high}")


def routes(lang, choices, recommend):
    if lang in ("google_en", "en"):
        yield EN, "whole_entry", ["definitions"]
        yield EN, "noad_respelling", ["pronunciation"]
    else:
        yield recommend(choices[LANGUAGES[lang]]["English"])[0], "whole_entry", ["definitions"]
        if lang == "zh_cn":
            yield ZH, "xiandai_hanyu_sample", ["pos", "definitions", "examples"]
            yield ZH, "xiandai_hanyu_sample", ["pinyin"]


def test_note(col, model, editor, backend, conn, row):
    note = col.new_note(model)
    word = row["word"]
    note["Front"] = escape(word)
    attempts = []
    lookup = backend.lookup

    def record(query):
        raw = lookup(query)
        attempts.append((query, raw))
        return raw

    backend.lookup = record
    try:
        changed = editor.on_editor_did_unfocus_field(False, note, 0)
    finally:
        backend.lookup = lookup
    query, raw = attempts[-1] if attempts else (None, None)
    output = note["Back"]
    errors = []
    if not attempts or backend.get_selected_dictionary() != conn["dict_name"]:
        errors.append("routing")
    # An exact XML title can have no DictionaryServices text lookup.
    if bool(output) != bool(changed) or (output and not raw and conn["profile"] != "structured"):
        errors.append("editor")
    if conn["profile"] == "whole_entry":
        expected = '<span class="def">' + escape(raw) + '</span>' if raw else ""
        if expected != output:
            errors.append("whole_text")
    col.add_note(note, 1)
    saved = col.get_note(note.id)
    if saved["Back"] != normalize("NFC", output) or saved["Front"] != normalize("NFC", escape(word)):
        errors.append("persistence")
    answer = saved.cards()[0].answer()
    if output and saved["Back"] not in answer:
        errors.append("card_html")
    return dict(**row, **conn, query=query, raw=raw, output=output, errors=errors,
                status="filled" if output else "blank" if raw else "miss")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--chinese-parts", action="store_true",
                        help="Check individual Chinese fields in a separate report")
    args = parser.parse_args()
    dest = OUT / "chinese_parts" if args.chinese_parts else OUT
    dest.mkdir(exist_ok=True)
    sources = json.loads((OUT / "sources.json").read_text())
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from aqt.qt import QApplication
    from anki.collection import Collection
    app = QApplication([])
    with TemporaryDirectory() as temp:
        with ZipFile(args.archive) as archive:
            archive.extractall(Path(temp) / "mmdl")
        sys.path.insert(0, temp)
        from mmdl import editor, _get_macos_dict
        from mmdl.dictionary_metadata import language_choices
        from mmdl.packs import recommended_sources
        backend = _get_macos_dict()
        choices = language_choices(backend.list_dictionary_details(), {})
        col = Collection(str(Path(temp) / "frequency.anki2"))
        try:
            model = col.models.by_name("Basic")
            connections = []
            cfg = {"note_types": {model["name"]: {"connections": connections}}}
            editor._cfg = lambda: cfg
            totals = {}
            for lang, source in sources.items():
                if args.chinese_parts and lang != "zh_cn":
                    continue
                path = OUT / (lang + ".txt")
                if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
                    raise ValueError("Frequency file changed")
                rows = list(sample(path, args.count))
                jobs = routes(lang, choices, recommended_sources)
                if args.chinese_parts:
                    from mmdl.profiles import CHINESE_SAMPLE, profile_parts
                    jobs = [(ZH, "xiandai_hanyu_sample", [p]) for p in profile_parts(CHINESE_SAMPLE)]
                for name, profile, parts in jobs:
                    key = lang + "_" + profile + "_" + parts[0]
                    connections[:] = [dict(dict_name=name, profile=profile, parts=parts,
                                          input_field="Front", output_field="Back")]
                    totals[key] = counts = Counter()
                    with (dest / (key + ".jsonl")).open("w") as stream:
                        for row in rows:
                            result = test_note(col, model, editor, backend, connections[0], row)
                            counts[result["status"]] += 1
                            counts.update(result["errors"])
                            stream.write(json.dumps(result, ensure_ascii=False) + "\n")
                    print(key, counts, flush=True)
                    (dest / "run.json").write_text(json.dumps(dict(
                        package=hashlib.sha256(args.archive.read_bytes()).hexdigest(),
                        count=args.count, totals=totals), indent=2))
        finally:
            col.close()


if __name__ == "__main__":
    main()
