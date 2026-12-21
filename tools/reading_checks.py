"""Exercise saved XML fields in an isolated packaged Anki run."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from tools.frequency_anki import test_note
from tools.language_lists import FOLDER
from tools.universal_audit import OUT


def check(archive, col, model, editor, backend, gui, prepare, conn):
    from mmdl.structured import extract, render
    from mmdl.structured_lookup import compact

    summary = {}
    samples = []
    for name, direction in (("pairs_en_zh_cn", "en-zh"), ("pairs_ja_zh_cn", "ja-zh"),
                            ("frequency_ko", "ko-en"), ("sdcc", "")):
        path = FOLDER / (name+".jsonl")
        if name == "sdcc":
            path = OUT.parent / "frequency/zh_cn_xiandai_hanyu_sample_pos.jsonl"
        rows = list(map(json.loads, path.read_text().splitlines()))
        dictionary = rows[0]["dict_name"]
        index = prepare(backend, dictionary).result()
        conn.update(dict_name=dictionary, direction=direction)
        counts = Counter()
        bilingual = direction in ("en-zh", "ja-zh")
        if bilingual:
            options = gui.FormatOptions(dictionary, "structured", ["reading"])
            assert set(options.parts()) == {"definition_reading", "example_reading"}
        for row in rows:
            word = row["query"]
            if name == "frequency_ko" and word not in ("완전히", "여전히"):
                continue
            root, status = index.resolve(word, direction, row["raw"])
            if root is None:
                counts["unresolved"] += 1
                continue
            article = extract(root, index.bundle)
            if article.issues:
                counts["deferred"] += 1
                continue
            counts["resolved"] += 1
            if compact(article.visible()) == compact(row["raw"] or ""):
                counts["live_match"] += 1
            if name == "frequency_ko":
                assert status == "derivative" and article.values("headword") == [word]
                assert ("completely" if word == "완전히" else "as before") in article.values("definitions")
            selections = [["definitions", "examples", "example_translation"]]
            if bilingual:
                selections = [["definition_reading"], ["example_reading"], ["reading"],
                              ["examples"], ["example_translation"],
                              ["definitions", "definition_reading", "examples",
                               "example_translation", "example_reading"]]
                assert render(article, {"reading"}) == render(article, {"definition_reading", "example_reading"})
                for f in article.fragments:
                    if f.part in ("definition_reading", "example_reading"):
                        counts[f.part] += 1
                        target = "definitions" if f.part == "definition_reading" else "example_translation"
                        assert f.translation and sum(
                            x.translation == f.translation and x.part == target and x.example == f.example
                            for x in article.fragments) == 1
            outputs = []
            for parts in selections:
                conn["parts"] = parts
                result = test_note(col, model, editor, backend, conn, dict(word=word))
                assert not result["errors"] and result["raw"] == row["raw"]
                expected = render(article, set(parts))
                if ("definitions" in parts or direction == "en-zh") and not article.values("definitions") and article.values("references"):
                    linked = index.follow(root, direction)
                    if linked is not None:
                        target = extract(linked, index.bundle)
                        if target.values("definitions") and not target.issues:
                            if "definitions" not in parts:
                                assert result["output"] == (render(target, set(parts)) or expected)
                                outputs.append(result["output"])
                                counts["notes"] += 1
                                continue
                            counts["linked"] += 1
                            expected = render(target, set(parts))
                            assert 'class="mmdl-reference"' in result["output"]
                            assert result["output"].endswith("<br>" + expected)
                            outputs.append(result["output"])
                            counts["notes"] += 1
                            continue
                assert result["output"] == expected, (name, word, parts)
                counts["notes"] += 1
                outputs.append(result["output"])
            if (word in ("有", "吧", "哪里", "道", "大麻", "假释", "완전히", "여전히")
                    or (bilingual and outputs[0] and outputs[1] and len(outputs[-1]) < 4000)):
                samples.append(dict(source=name, word=word, output=outputs[-1], raw=row["raw"]))
        summary[name] = counts
        print(name, counts, flush=True)
    (OUT / "reading_checks.json").write_text(json.dumps(dict(
        package=sha256(archive.read_bytes()).hexdigest(), summary=summary, samples=samples),
        ensure_ascii=False, indent=2))
