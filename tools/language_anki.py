"""Compare common and less frequent surface forms across all guided languages."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.frequency_anki import test_note
from tools.language_lists import FOLDER

BANDS = [(1, 500), (501, 2000), (2001, 4500)]


def samples(code, source):
    data = (FOLDER / (code + ".txt")).read_bytes()
    if hashlib.sha256(data).hexdigest() != source["sha256"]:
        raise ValueError("Unexpected frequency data")
    lines = data.decode("utf-8-sig").splitlines()
    for low, high in BANDS:
        pool = []
        for rank, line in enumerate(lines[low-1:high], low):
            word = line.rsplit(maxsplit=1)[0] if line.strip() else ""
            if any(c.isalpha() for c in word):
                pool.append((rank, word))
        for rank, word in sorted(random.Random(684 + low).sample(pool, 100)):
            yield dict(rank=rank, word=word, band=f"{low}-{high}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    sources = json.loads((FOLDER / "sources.json").read_text())
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from aqt.qt import QApplication
    from anki.collection import Collection
    app = QApplication([])
    with TemporaryDirectory() as temp:
        with ZipFile(args.archive) as archive:
            archive.extractall(Path(temp) / "mmdl")
        sys.path.insert(0, temp)
        from mmdl import editor, _get_macos_dict
        from mmdl.dictionary_metadata import language_choices, language_name
        from mmdl.packs import recommended_sources
        backend = _get_macos_dict()
        details = backend.list_dictionary_details()
        choices = language_choices(details, {})
        names = {code: language_name({"zh_cn": "zh_CN", "zh_tw": "zh_TW"}.get(code, code))
                 for code in sources}
        if set(names.values()) != set(choices):
            raise ValueError("Installed language choices differ from the sample set")
        col = Collection(str(Path(temp) / "all.anki2"))
        try:
            model = col.models.by_name("Basic")
            conn = dict(input_field="Front", output_field="Back",
                        profile="whole_entry", parts=["definitions"])
            editor._cfg = lambda: {"note_types": {model["name"]: {"connections": [conn]}}}
            report = dict(package=hashlib.sha256(args.archive.read_bytes()).hexdigest(),
                          frequency={}, controls={}, pairs={})
            def run(section, key, name, rows):
                conn["dict_name"] = name
                counts = Counter()
                with (FOLDER / (section + "_" + key + ".jsonl")).open("w") as stream:
                    for row in rows:
                        result = test_note(col, model, editor, backend, conn, row)
                        counts[result["status"]] += 1
                        counts["errors"] += len(result["errors"])
                        if result["output"]:
                            counts[row["band"]] += 1
                        stream.write(json.dumps(result, ensure_ascii=False) + "\n")
                report[section][key] = dict(name=name, counts=counts)
                (FOLDER / "run.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
            for code, language in names.items():
                targets = choices[language]
                target = "English" if "English" in targets else language
                name = recommended_sources(targets[target])[0]
                rows = list(samples(code, sources[code]))
                run("frequency", code, name, rows)
                for other, dictionaries in targets.items():
                    if other != target:
                        label = code + "_" + next(k for k, v in names.items() if v == other)
                        run("pairs", label, recommended_sources(dictionaries)[0], rows)
                print(language, report["frequency"][code]["counts"], flush=True)
            installed = {Path(d["path"]).name: d["name"] for d in details}
            for item in json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]:
                source = Path("datasets/step5/layouts") / (item["id"] + ".json")
                if source.exists():
                    rows = json.loads(source.read_text())["rows"]
                    run("controls", item["id"], installed[item["bundle"]],
                        (dict(word=r["word"], band="layout") for r in rows if r["word"]))
            print("Dictionaries", len(report["controls"]))
        finally:
            col.close()


if __name__ == "__main__":
    main()
