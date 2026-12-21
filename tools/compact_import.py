"""Check a two-column HTML TSV via Anki's native importer in a fresh collection."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

HEADER = ["#separator:tab", "#html:true", "#columns:Front\tBack"]


def verify(source):
    from anki.collection import Collection
    from anki.import_export_pb2 import ImportCsvRequest

    with TemporaryDirectory() as directory:
        path = Path(directory) / "input.tsv"
        path.write_bytes(source.read_bytes())
        lines = path.read_text(encoding="utf-8-sig").split("\n")
        if lines[-1] == "":
            lines.pop()
        if lines[:3] != HEADER or len(lines) <= 3:
            raise ValueError("Expected a two-column HTML TSV header followed by notes")
        expected = Counter()
        for number, line in enumerate(lines[3:], start=4):
            fields = tuple(line.split("\t"))
            if len(fields) != 2 or not all(fields):
                raise ValueError(f"Expected two nonempty fields on line {number}")
            expected[fields] += 1

        col = Collection(str(Path(directory) / "check.anki2"))
        try:
            metadata = col.get_csv_metadata(str(path), None)
            if not metadata.is_html or list(metadata.column_labels) != ["Front", "Back"]:
                raise ValueError("Anki did not recognize the HTML flag and columns")
            col.import_csv(ImportCsvRequest(path=str(path), metadata=metadata))
            actual = Counter()
            for nid in col.find_notes(""):
                note = col.get_note(nid)
                if len(note.cards()) != 1:
                    raise ValueError(f"Expected one card for note {nid}")
                actual[tuple(note.fields)] += 1
            if actual != expected:
                raise ValueError(f"Missing or changed rows: {(expected - actual).total()}, "
                                 f"unexpected rows: {(actual - expected).total()}")
            if col.card_count() != expected.total():
                raise ValueError("Card count differs from source row count")
            print(f"Verified {actual.total()} notes and {col.card_count()} cards")
        finally:
            col.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tsv", type=Path)
    verify(parser.parse_args().tsv)
