"""Large synthetic test using Anki's bundled Python and a temporary collection.

Exercise the packaged Fill Deck code on a worker with a predictable dictionary.
Run the normal desktop test separately for actual Qt callbacks and macOS lookup.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from anki.collection import AddNoteRequest, Collection
import aqt.operations
from aqt.qt import QApplication

SIZE = 25000
PROTECTED = '<img src="synthetic.png">'


class Dictionary:
    def select_dictionary(self, name):
        assert name == "Test"

    def lookup(self, word):
        if word.startswith("miss"):
            return None
        return word + " noun " + "Example definition. " * 36


class Worker:
    """Wait for the worker before checking the results on the calling thread."""

    def __init__(self, parent, op):
        self.collection = parent.col
        self.operation = op

    def success(self, callback):
        self.callback = callback
        return self

    def run_in_background(self):
        with ThreadPoolExecutor(max_workers=1) as pool:
            self.callback(pool.submit(self.operation, self.collection).result())


def seed(collection):
    model = collection.models.by_name("Basic")
    decks = [collection.decks.id("Large_"), collection.decks.id("Large_::Subdeck")]
    outside = collection.decks.id("Large1")
    for start in range(0, SIZE, 500):
        batch = []
        for i in range(start, min(start + 500, SIZE)):
            note = collection.new_note(model)
            note["Front"] = f"miss{i}" if i % 10 == 1 else f"word{i}"
            note["Back"] = PROTECTED if i % 10 == 0 else ""
            batch.append(AddNoteRequest(note=note, deck_id=decks[i % 2]))
        collection.add_notes(batch)
    sentinel = collection.new_note(model)
    sentinel["Front"] = "outside"
    collection.add_note(sentinel, outside)
    return decks[0]


def exercise(collection, gui, editor):
    deck_id = seed(collection)
    gui.mw = SimpleNamespace(col=collection)
    connection = dict(input_field="Front", output_field="Back", dict_name="Test",
                      profile="formatted", parts=["definitions"])
    editor._cfg = lambda: {"note_types": {"Basic": {"connections": [connection]}}}
    dialog = gui.FillDeckDialog(None)
    dialog._deck_combo.setCurrentIndex(dialog._deck_combo.findData(deck_id))
    start = perf_counter()
    assert len(dialog._note_ids()) == SIZE
    print(f"{SIZE:,} notes selected in {perf_counter()-start:.3f}s")

    def snapshot():
        return dict(collection.db.all("select id, flds from notes"))

    original = snapshot()
    start = perf_counter()
    dialog._do_fill()
    elapsed = perf_counter() - start
    changed = 0
    for nid, fields in snapshot().items():
        front, old = original[nid].split("\x1f")
        if old or front == "outside" or front.startswith("miss"):
            assert fields == original[nid]
        else:
            saved, answer = fields.split("\x1f")
            assert saved == front and front in answer and "<details>" in answer
            changed += 1
    assert changed == SIZE * 8 // 10
    assert gui.showInfo.call_args.args[0].startswith(f"Filled {changed} of {SIZE} notes.")
    print(f"{changed:,} changed in {elapsed:.2f}s including deck search and save")
    start = perf_counter()
    collection.undo()
    undo_time = perf_counter() - start
    assert snapshot() == original
    assert collection.note_count() == SIZE + 1
    print(f"Single undo restored every field in {undo_time:.2f}s")
    if sys.platform == "darwin":
        print(f"Peak process RSS including test data: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20:.1f} MiB")


app = QApplication([])
with TemporaryDirectory() as temp:
    with ZipFile(sys.argv[1]) as archive:
        archive.extractall(Path(temp) / "mmdl")
    sys.path.insert(0, temp)
    from mmdl import editor, gui

    col = Collection(str(Path(temp) / "large.anki2"))
    try:
        with patch("mmdl.dict_lookup.MacOSDictionary", Dictionary), patch.object(
                aqt.operations, "CollectionOp", Worker), patch.object(gui, "showInfo"):
            exercise(col, gui, editor)
    finally:
        col.close()
