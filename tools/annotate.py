"""Prepare local review material from dictionary markup, independent of parser output."""
import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.evaluate import content, spans


def evidence(row):
    root = ET.fromstring(row["xml"])
    groups = []
    for group in spans(root, "sg"):
        for block in spans(group, "se1"):
            senses = []
            for sense in spans(block, "msDict"):
                senses.append({key: [content(node) for node in spans(sense, token)]
                               for key, token in (("definitions", "df"), ("examples", "ex"))})
            groups.append(dict(labels=[content(n) for n in spans(block, "pos")], senses=senses))
    readings = [content(n) for header in spans(root, "hg") for n in spans(header, "ph")]
    return dict(word=row["word"], raw=row["raw"], readings=readings, groups=groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.capture.read_text(encoding="utf8"))
    rows = [evidence(row) for row in data["entries"]]
    with args.out.open("x", encoding="utf8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print(f"{len(rows)} entries")
    for field in ("definitions", "examples"):
        n = sum(any(s[field] for g in r["groups"] for s in g["senses"]) for r in rows)
        print(f"{n} entries with tagged {field}")


if __name__ == "__main__":
    main()
