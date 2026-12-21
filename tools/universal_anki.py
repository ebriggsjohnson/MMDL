"""Verify packaged XML lookup against frequency captures in a temporary collection."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.frequency_anki import test_note
from tools.language_lists import FOLDER
from tools.universal_audit import OUT
from tools.universal_replay import direction


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--readings", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--report", default="anki.json", choices=("anki.json", "candidate.json"))
    args = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from aqt.qt import QApplication
    from anki.collection import Collection
    app = QApplication([])
    with TemporaryDirectory() as temp:
        with ZipFile(args.archive) as archive:
            archive.extractall(Path(temp) / "mmdl")
        sys.path.insert(0, temp)
        from mmdl import editor, gui, _get_macos_dict
        from mmdl.structured_lookup import prepare
        from mmdl.dictionary_sources import SOURCES
        from mmdl.dictionary_metadata import language_choices
        backend = _get_macos_dict()
        details = backend.list_dictionary_details()
        if not details:
            raise RuntimeError("Local DictionaryServices access required")
        col = Collection(str(Path(temp) / "review.anki2"))
        try:
            model = col.models.by_name("Basic")
            conn = dict(input_field="Front", output_field="Back", profile="structured",
                        parts=["definitions"])
            editor._cfg = lambda: {"note_types": {model["name"]: {"connections": [conn]}}}
            if args.readings:
                from tools.reading_checks import check
                return check(args.archive, col, model, editor, backend, gui, prepare, conn)
            if args.preview:
                dialog = gui.LanguageSetupDialog(None, ["Front", "Back"], {}, language_choices(details, {}))
                dialog._language.setCurrentIndex(dialog._language.findData("Spanish"))
                dialog._target.setCurrentIndex(dialog._target.findData("English"))
                dialog._word.setText("soy")
                dialog.options.combo.setCurrentIndex(dialog.options.combo.findData("structured"))
                saved = dialog.get_connection()
                assert saved["direction"] == "es-en", saved
                prepare(backend, saved["dict_name"]).result()
                dialog._preview_word()
                dialog.show()
                app.processEvents()
                dialog.grab().save(str(OUT / "preview.png"))
                print("Spanish", saved, dialog._preview.toPlainText()[:72])
                assert "to be" in dialog._preview.toPlainText()
                dialog._direction.setCurrentIndex(dialog._direction.findData("en-es"))
                assert "soja" in dialog._preview.toPlainText()
                if not args.controls:
                    return
            if args.controls:
                from xml.etree import ElementTree as ET
                from mmdl.dictionary_sources import route
                from mmdl.profiles import connection_profiles
                from tools.layout_checks import DEST
                summary = {}
                for name, (bundle, _, sides) in SOURCES.items():
                    index = prepare(backend, name).result()
                    counts = Counter()
                    parts = connection_profiles(name)["structured"]["fields"]
                    conn.update(dict_name=name, parts=list(parts))
                    rows = json.loads((DEST / (bundle + ".json")).read_text())["rows"]
                    for row in rows:
                        if not row["word"]:
                            continue
                        ident = ET.fromstring(row["xml"]).get("id", "")
                        conn["direction"] = route(bundle, ident) if sides else ""
                        result = test_note(col, model, editor, backend, conn, dict(word=row["word"]))
                        counts["total"] += 1
                        counts["filled"] += bool(result["output"])
                        counts["errors"] += len(result["errors"])
                        if result["output"] and not result["raw"]:
                            from mmdl.structured import render, extract
                            xml = ET.fromstring(row["xml"])
                            selected, status = index.resolve(row["word"], conn["direction"], None)
                            if (status != "exact" or selected.get("id") != ident or
                                    render(extract(xml, bundle), set(parts)) != result["output"]):
                                counts["errors"] += 1
                            counts["xml_only"] += 1
                        if result["errors"]:
                            print(row["word"], result["errors"])
                    summary[name] = counts
                (OUT / "controls.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
                print("Controls", len(summary), sum(summary.values(), Counter()),
                      [name for name, counts in summary.items() if not counts["filled"]])
                return
            run = json.loads((FOLDER / "run.json").read_text())
            groups = defaultdict(list)
            for section in ("frequency", "pairs"):
                for k, row in run[section].items():
                    code = next(c for c in run["frequency"] if k == c or k.startswith(c + "_"))
                    groups[row["name"]].append((code, section + "_" + k + ".jsonl"))
            result = dict(package=sha256(args.archive.read_bytes()).hexdigest(), choices={})
            for name, files in sorted(groups.items()):
                bundle, _, sides = SOURCES[name]
                prepare(backend, name).result()
                expected = json.loads((OUT / "replay" / (bundle + ".json")).read_text())["results"]
                for code, filename in files:
                    conn.update(dict_name=name, direction=direction(code, sides))
                    counts = Counter()
                    samples = {}
                    outputs = []
                    for line in (FOLDER / filename).read_text().splitlines():
                        row = json.loads(line)
                        r = test_note(col, model, editor, backend, conn, dict(word=row["word"]))
                        counts["total"] += 1
                        counts["filled"] += bool(r["output"])
                        outputs.append(r["output"])
                        counts["technical_errors"] += len(r["errors"])
                        if r["output"]:
                            kind = "Linked entry" if "mmdl-reference" in r["output"] else "Definition"
                            if kind not in samples or row["word"] in ("soy", "ชั่วโมง", "कि", "কি"):
                                samples[kind] = [row["word"], r["output"]]
                        counts["changed_raw"] += r["raw"] != row["raw"]
                    counts["expected"] = expected[filename]["counts"].get("usable", 0)
                    digest = sha256(json.dumps(outputs).encode()).hexdigest()
                    result["choices"][filename] = dict(counts=counts, samples=samples, digest=digest,
                                                       direction=conn["direction"], name=name)
                    (OUT / args.report).write_text(json.dumps(result, ensure_ascii=False, indent=2))
                    print(filename, counts, flush=True)
        finally:
            col.close()


if __name__ == "__main__":
    main()
