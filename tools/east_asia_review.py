"""Offline East Asian header and inflection audit on frequency captures."""
from collections import Counter
import json
import unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET

from dictionary_sources import SOURCES
from structured_lookup import Index, compact
from structured import extract
from tools.language_lists import FOLDER
from tools.universal_audit import OUT
from tools.universal_replay import direction

DEST = OUT / 'east_asia'
CASES = 'frequency_ja frequency_yue frequency_ko pairs_en_yue pairs_en_ja pairs_en_ko pairs_ja_ja pairs_ko_ko pairs_ja_zh_cn pairs_zh_cn_ja'.split()


def capture():
    items = json.loads(Path("datasets/inventory.json").read_text())["dictionaries"]
    DEST.mkdir(exist_ok=True, parents=True)
    for case in CASES:
        rows = list(map(json.loads, (FOLDER / (case+'.jsonl')).read_text().splitlines()))
        bundle, version, sides = SOURCES[rows[0]["dict_name"]]
        side = direction("zh_cn" if case.startswith("pairs_zh_cn") else case.split("_")[1], sides)
        item, = [i for i in items if i["id"] == bundle]
        assert version == item["version"]
        body, = Path("/System/Library/AssetsV2").glob(
            "*DictionaryServices*/*/AssetData/" + item["bundle"] + "/Contents/Resources/Body.data")
        index = Index(body, bundle)
        with (DEST / (case+'.jsonl')).open("w") as f:
            for row in rows:
                root, status = index.resolve(row["query"], side, row["raw"])
                if root is None or not row["raw"]:
                    continue
                article = extract(root, bundle)
                if article.issues or compact(article.visible()) != compact(row["raw"]):
                    continue
                f.write(json.dumps(dict(word=row["word"], bundle=bundle,
                                        xml=ET.tostring(root, encoding="unicode"),
                                        raw=row["raw"]), ensure_ascii=False)+"\n")


def check_fields(root, bundle, article):
    """Count at most once per entry. Flags are review leads, not error rates."""
    flags = set()
    pronunciations = article.values("pronunciation")
    heads = article.values("headword")

    def role(node):
        return node.get("class", "").partition(" ")[0]

    def content(node):
        return "".join(node.itertext()).strip()

    embedded = {n for block in root.iter() if role(block) in ("idmb", "cb", "trgg")
                for n in block.iter() if role(n) == "frmg"}
    for parent in root.iter():
        for child in parent:
            if role(parent) == "hw" and "ty_hom" in child.get("class", "").split():
                flags.add("homograph")
                if content(parent) in heads:
                    flags.add("number_in_headword")
            if role(parent) == "pr" and "ty_jyutping_sup" in child.get("class", "").split():
                flags.add("alternate_jyutping")
                alternate = content(child)
                plain = unicodedata.normalize("NFKC", alternate)
                if alternate != plain and plain in pronunciations and alternate in pronunciations:
                    flags.add("repeated_jyutping")
            if (bundle == "com.apple.dictionary.ja.Daijirin" and role(parent) == "fg"
                    and role(child) == "f" and content(child)):
                flags.add("written_form")
                if not any(content(child) in value for value in article.values("variants")):
                    flags.add("missing_written_form")
            if role(parent) == "frmg" and role(child) == "frm" and content(child):
                if parent in embedded:
                    flags.add("context_form")
                    if not any(content(child) in v for k in ("phrases", "labels") for v in article.values(k)):
                        flags.add("missing_context_form")
                    continue
                flags.add("inflection")
                if not any(content(child) in value for value in article.values("inflections")):
                    flags.add("missing_inflection")
    return flags


def report():
    results = {}
    for case in CASES:
        counts = Counter()
        for line in (DEST / (case + ".jsonl")).read_text().splitlines():
            row = json.loads(line)
            root = ET.fromstring(row["xml"])
            article = extract(root, row["bundle"])
            counts["captured"] += 1
            if compact(article.visible()) != compact(row["raw"]):
                counts["lost_alignment"] += 1
            counts.update(check_fields(root, row["bundle"], article))
        results[case] = counts
        print(case, dict(counts))
    (DEST / "summary.json").write_text(json.dumps(results, sort_keys=True, indent=2))


if __name__ == "__main__":
    capture()
    report()
