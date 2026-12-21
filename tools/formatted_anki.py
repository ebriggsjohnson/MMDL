"""Verify automatic whole-entry display against saved lookups in a disposable collection."""
import argparse
from collections import Counter
import hashlib
from html import unescape
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.frequency_anki import test_note
from tools.language_lists import FOLDER

DEST = Path("datasets/formatted")
ARCHIVE = Path("dist/mmdl-formatted.ankiaddon")


def source(html):
    return unescape(re.sub(r"<[^>]*>", "", re.sub(r"<summary[^>]*>.*?</summary>", "", html)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--out", type=Path, default=DEST)
    args = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from aqt.qt import QApplication
    from anki.collection import Collection
    app = QApplication([])
    args.out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as temp:
        with ZipFile(args.archive) as archive:
            archive.extractall(Path(temp) / "mmdl")
        sys.path.insert(0, temp)
        from mmdl import editor, _get_macos_dict
        backend = _get_macos_dict()
        if not backend or not backend.list_dictionary_details():
            raise RuntimeError("Local DictionaryServices access required")
        if not any(FOLDER.glob("frequency_*.jsonl")):
            raise RuntimeError("Missing local language_anki captures")
        col = Collection(str(Path(temp)/"check.anki2"))
        try:
            model = col.models.by_name("Basic")
            conn = dict(profile="formatted", parts=["definitions"], input_field="Front", output_field="Back")
            editor._cfg = lambda: {"note_types": {model["name"]: {"connections":[conn]}}}
            run = dict(package=hashlib.sha256(args.archive.read_bytes()).hexdigest(), routes={})
            for pattern in ("frequency_*", "pairs_*", "controls_*"):
                for path in sorted(FOLDER.glob(pattern+".jsonl")):
                    counts = Counter()
                    with (args.out/path.name).open("w") as out:
                        for row in map(json.loads, path.read_text().splitlines()):
                            conn["dict_name"] = row["dict_name"]
                            r = test_note(col, model, editor, backend, conn, dict(word=row["word"]))
                            raw, html = r["raw"] or "", r["output"]
                            counts["total"] += 1
                            counts["changed"] += raw != (row["raw"] or "")
                            counts["errors"] += len(r["errors"])
                            counts["lost"] += source(html) != raw
                            counts["filled"] += bool(html)
                            counts["folded"] += "<details>" in html
                            if html:
                                out.write(json.dumps(r, ensure_ascii=False)+"\n")
                    run["routes"][path.stem] = counts
                    (args.out/"run.json").write_text(json.dumps(run,indent=2))
            for pattern in ("frequency_", "pairs_", "controls_"):
                rows = [v for k,v in run["routes"].items() if k.startswith(pattern)]
                print(pattern,len(rows),sum(rows,Counter()))
            if any(row[key] for row in run["routes"].values() for key in ("errors", "changed", "lost")):
                raise SystemExit("Review lookup, persistence or text differences in run.json")
        finally:
            col.close()


if __name__ == "__main__":
    main()
