"""Compare two extractors with the SDCC XML development parser on aligned frequency data."""
from collections import Counter
import json
import re
import unicodedata

from entry_parser import parse_entry
from formatter import render_entry
from profiles import CHINESE_SAMPLE
from structured import extract
from tools.chinese_fields_review import OUT, records
from tools.sdcc import candidate, select_candidate

FIELDS = ("pos", "definitions", "examples", "pronunciation")
BUNDLE = "com.apple.dictionary.zh_CN.SDCC"


def fields(entry):
    values = {part: [] for part in FIELDS}

    def add(part, text):
        if text.strip():
            values[part].append(text.strip())

    def visit(item):
        add("pronunciation", getattr(item, "pronunciation", ""))
        add("pos", getattr(item, "pos", ""))
        add("pos", getattr(item, "sections", {}).get("shared_pos", ""))
        add("definitions", getattr(item, "definition", ""))
        for example in getattr(item, "examples", []):
            add("examples", example)
        for name in ("senses", "subsenses", "subentries"):
            for child in getattr(item, name, []):
                visit(child)

    visit(entry)
    return values


def normalized(values):
    # Keep item boundaries and pinyin tone marks. Ignore separator punctuation.
    return ["".join(unicodedata.normalize("NFC", text).split()).strip("。|｜") for text in values]


def xml_pieces(definitions):
    # tools.sdcc prefixes sense registers to the definition. Keep each one
    # in order, including a register on a parent with only lettered subsenses.
    pieces = []
    for value in definitions:
        match = re.match(r"〈[^〉]+〉", value)
        if match:
            pieces.append(match.group())
            value = value[match.end():]
        if value:
            pieces.append(value)
    return pieces


def structured_pieces(article):
    # Exclude header and entry-wide registers, which SDCC also stores separately.
    return [f.text.strip() for f in article.fragments if not f.incomplete and f.text.strip()
            and (f.part == "definitions" or
                 (f.part == "labels" and article.groups.get(f.scope) == "se2"))]


def combined(entry):
    return render_entry(entry, {"pos", "definitions", "examples"}, CHINESE_SAMPLE)


def main():
    counts = Counter()
    rows = []
    for word, raw, roots, stored in records("frequency"):
        expected, status = select_candidate(roots, raw)
        counts[status] += 1
        if not expected:
            continue
        root, = [r for r in roots if candidate(r, raw)[0] is not None]
        article = extract(root, BUNDLE)
        if article.issues:
            raise ValueError((word, article.issues))
        parsed = parse_entry(word, raw, CHINESE_SAMPLE)
        reference = fields(expected)
        actual = combined(parsed)
        row = dict(word=word, xml=reference, preset=fields(parsed),
                   structured={k: article.values(k) for k in FIELDS},
                   preset_render=actual == combined(expected))
        row["xml_pieces"] = xml_pieces(reference["definitions"])
        row["structured_pieces"] = structured_pieces(article)
        counts["preset_render"] += row["preset_render"]
        counts["nested"] += any(getattr(s, "subsenses", []) or getattr(s, "subentries", [])
                                for s in expected.senses) or bool(getattr(expected, "subentries", []))
        counts["saved_render"] += actual == stored
        for k in FIELDS:
            counts["nonempty_" + k] += bool(reference[k])
        for name in ("preset", "structured"):
            differences = [k for k in FIELDS if normalized(row[name][k]) != normalized(reference[k])]
            row[name + "_differences"] = differences
            counts[name + "_all"] += not differences
            for k in FIELDS:
                counts[name + "_" + k] += k not in differences
        other = set(row["structured_differences"]) - {"definitions"}
        row["reconciled"] = not other and normalized(row["xml_pieces"]) == normalized(row["structured_pieces"])
        counts["structured_all_with_registers"] += row["reconciled"]
        counts["preset_render_different_structured_agrees"] += not row["preset_render"] and row["reconciled"]
        rows.append(row)
    counts["unique_queries"] = len({row["word"] for row in rows})
    print(counts)
    for row in rows:
        if not row["preset_render"] or not row["reconciled"]:
            print(row["word"], row["preset_differences"], row["structured_differences"])
    (OUT / "sdcc_comparison.json").write_text(json.dumps(
        dict(counts=counts, rows=rows), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
