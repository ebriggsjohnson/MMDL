"""Capture unique duplicate-title queries and audit visible SDCC matches."""
import argparse
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.index import session
from tools.sdcc import select_candidate

FOLDER = Path("datasets/step5")
CAPTURE = FOLDER / "duplicates.jsonl"


def capture():
    from dict_lookup import MacOSDictionary
    db = MacOSDictionary()
    name = "现代汉语规范词典"
    item, = [item for item in db.list_dictionary_details() if item["name"] == name]
    db.select_dictionary(name)
    body = Path(item["path"]) / "Contents/Resources/Body.data"
    FOLDER.mkdir(exist_ok=True, parents=True)
    with session(body, Path("datasets/index/SDCC.sqlite"),
                 "com.apple.dictionary.zh_CN.SDCC", "1.1") as index, CAPTURE.open("x") as out:
        query = "SELECT title FROM records WHERE title != '' GROUP BY title HAVING count(*) > 1"
        for word, in index.db.execute(query):
            entries = [ET.tostring(root, encoding="unicode")
                       for kind, root in index.find(word) if kind == "exact"]
            row = dict(word=word, raw=db.lookup(word), entries=entries)
            out.write(json.dumps(row, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true")
    if parser.parse_args().capture:
        capture()
    counts = Counter()
    with CAPTURE.open() as rows:
        for line in rows:
            row = json.loads(line)
            roots = (ET.fromstring(x) for x in row["entries"])
            _, status = select_candidate(roots, row["raw"])
            counts[status] += 1
    print(counts)


if __name__ == "__main__":
    main()
