"""Recheck saved Chinese answers for language leakage and disconnected reading fields."""
from collections import Counter
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from zipfile import ZipFile

from dictionary_sources import SOURCES
from structured_lookup import Index
from structured import extract
from tools.chinese_fields_review import records
from tools.sdcc import select_candidate
from tools.language_lists import FOLDER
from tools.universal_audit import OUT

PARTS = {"definitions", "definition_reading", "examples", "example_translation", "example_reading"}
ARCHIVE = Path("dist/mmdl-fields.ankiaddon")


def values(html, field):
    return [unescape(v) for v in re.findall(r'class="mmdl-' + field + r'">([^<]+)', html)]


def inventory(name):
    bundle, version, _ = SOURCES[name]
    items = json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
    item, = [i for i in items if i["id"] == bundle]
    assert version == item["version"]
    body, = Path("/System/Library/AssetsV2").glob(
        "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
    return Index(body, bundle)


def role(node):
    return node.get("class", "").partition(" ")[0]


def english_targets(root):
    for group in root.iter():
        if role(group) != "trg":
            continue
        if any(role(n) == "oup_label" and "".join(n.itertext()).strip() == "English" for n in group):
            for n in group:
                if role(n) == "trans":
                    yield "".join(n.itertext()).strip()


def alternatives():
    """Find competing readings and senses even when the selected article matches."""
    rows, counts = [], Counter()
    for word, raw, roots, _ in records("frequency"):
        expected, _ = select_candidate(roots, raw)
        if not expected:
            continue
        counts["aligned"] += 1
        if len(roots) < 2:
            continue
        choices = []
        for root in roots:
            article = extract(root, "com.apple.dictionary.zh_CN.SDCC")
            if article.issues or not article.values("definitions"):
                continue
            choices.append(dict(id=root.get("id"), reading=article.values("pronunciation"),
                                pos=article.values("pos"), first=article.values("definitions")[0]))
        if len(choices) < 2:
            continue
        counts["multiple_articles"] += 1
        counts["multiple_readings"] += len({tuple(c["reading"]) for c in choices}) > 1
        counts["same_reading_alternatives"] += sum(
            c["reading"] == [expected.pronunciation] for c in choices) > 1
        rows.append(dict(word=word, selected=expected.pronunciation, original=raw, choices=choices))
    print("sdcc", counts)
    return dict(counts=counts, details=rows)


def main():
    saved = json.loads((OUT / "reading_checks.json").read_text())
    assert sha256(ARCHIVE.read_bytes()).hexdigest() == saved["package"]
    with ZipFile(ARCHIVE) as archive:
        for filename in archive.namelist():
            if filename.startswith(("structured", "dictionary_")) and filename.endswith(".py"):
                assert archive.read(filename) == Path(filename).read_bytes()
    results = {"sdcc": alternatives()}
    for source, side in (("pairs_ja_zh_cn", "ja-zh"), ("pairs_en_zh_cn", "en-zh")):
        rows = list(map(json.loads, (FOLDER / (source + ".jsonl")).read_text().splitlines()))
        index = inventory(rows[0]["dict_name"])
        counts, details = Counter(), []
        samples = {(s["word"], s["raw"]): s["output"] for s in saved["samples"] if s["source"] == source}
        for row in rows:
            word, raw = row["query"], row["raw"]
            html, status = index.lookup(word, side, raw, PARTS)
            if not html:
                continue
            counts["answered"] += 1
            native = (word, raw) in samples
            if native:
                assert html == samples[word, raw]
                counts["saved"] += 1
            root, _ = index.resolve(word, side, raw)
            flags = {}
            if status == "redirect":
                counts["redirect"] += 1
                root = index.follow(root, side)
            for field in ("definition_reading", "example_reading", "examples", "example_translation"):
                together = values(html, field)
                alone = values(index.lookup(word, side, raw, {field})[0], field)
                if together != alone:
                    flags["disconnected_" + field] = dict(together=together, alone=alone)
                if field.endswith("_reading"):
                    mixed = [v for v in together if re.search("[一-鿿ぁ-ヿ]", v)]
                    if mixed:
                        flags["mixed_" + field] = mixed
            english = [v for v in english_targets(root) if v in values(html, "definitions")]
            if english:
                flags["english_in_definitions"] = english
                counts["english_spans"] += len(english)
            if flags:
                counts.update(flags.keys())
                if native:
                    counts.update("saved_" + k for k in flags)
                details.append(dict(word=word, status=status, native=native, flags=flags))
        print(source, counts)
        results[source] = dict(counts=counts, details=details)
    (OUT / "sdcc_stress.json").write_text(json.dumps(
        dict(package=saved["package"], results=results), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
