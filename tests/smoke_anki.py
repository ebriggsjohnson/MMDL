"""Isolated packaged add-on smoke test with Anki's own Python, Qt and temporary collection."""
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from anki.collection import Collection
from aqt.qt import QApplication
import aqt.operations

app = QApplication([])
with TemporaryDirectory() as temp:
    with ZipFile(sys.argv[1]) as archive:
        archive.extractall(Path(temp) / "mmdl")
    sys.path.insert(0, temp)
    from mmdl import gui, editor
    from mmdl.dictionary_metadata import language_choices

    class Dictionary:
        def list_dictionaries(self):
            return [("Sample", "Sample"), ("New Oxford American Dictionary", "NOAD")]

        def select_dictionary(self, name):
            self.name = name

        def lookup(self, word):
            if self.name == "New Oxford American Dictionary":
                return word + " | dēmō | sample answer"
            return "sample answer for " + word

    class Operation:
        def __init__(self, parent, op):
            self.op = op

        def success(self, callback):
            self.callback = callback
            return self

        def run_in_background(self):
            self.callback(self.op(col))

    col = Collection(str(Path(temp) / "test.anki2"))
    try:
        model = col.models.by_name("Basic")
        fields = [f["name"] for f in model["flds"]]
        choices = language_choices([dict(name="Sample", language="French / English")], {})
        with patch("mmdl._get_macos_dict", return_value=Dictionary()):
            dialog = gui.LanguageSetupDialog(None, fields, {}, choices)
            dialog._language.setCurrentIndex(dialog._language.findData("French"))
            assert dialog._target.currentText() == "English"
            assert "sample answer for eau" in dialog._preview.toPlainText()
            dialog._save()
            assert dialog.result() == 1
            conn = dialog.get_connection()
            assert (conn["input_field"], conn["output_field"]) == ("Front", "Back")
            english = gui.LanguageSetupDialog(None, fields, {},
                {"English": {"English": ["New Oxford American Dictionary"]}})
            english._language.setCurrentIndex(1)
            assert "sample answer" in english._preview.toPlainText()
            english.options.combo.setCurrentIndex(english.options.combo.findData("noad_respelling"))
            assert english._preview.toPlainText() == "dēmō"
            conn = english.get_connection()
            assert conn["parts"] == ["pronunciation"]
            cfg = {"note_types": {model["name"]: {"connections": [conn]}}}
            editor._cfg = lambda: cfg
            note = col.new_note(model)
            note["Front"] = "sample"
            assert editor.on_editor_did_unfocus_field(False, note, 0)
            assert "dēmō" in note["Back"]
            cfg["overwrite_existing"] = True
            assert not editor.on_editor_did_unfocus_field(False, note, 0)
            cfg["overwrite_existing"] = False
            note["Back"] = ""
            col.add_note(note, 1)
            other = col.new_note(model)
            other["Front"], other["Back"] = "other", "preserve me"
            col.add_note(other, 1)
            gui.mw = SimpleNamespace(col=col)
            def select_deck(deck_id):
                fill = gui.FillDeckDialog(None)
                assert not fill._btn_fill.isEnabled() and fill._note_ids() == []
                fill._deck_combo.setCurrentIndex(fill._deck_combo.findData(deck_id))
                assert fill._btn_fill.isEnabled()
                return fill

            scoped = {}
            for name in ["Demo_", "Demo_::Child", "Demo1", "Demo*", "current"]:
                scoped_note = col.new_note(model)
                scoped_note["Front"] = "sample"
                col.add_note(scoped_note, col.decks.id(name))
                scoped[name] = scoped_note.id
            for name in scoped:
                expected = {nid for key, nid in scoped.items()
                            if key == name or key.startswith(name + "::")}
                assert set(select_deck(col.decks.id(name))._note_ids()) == expected
            with patch("mmdl.dict_lookup.MacOSDictionary", Dictionary), patch.object(
                    aqt.operations, "CollectionOp", Operation), patch.object(gui, "showInfo"), patch(
                    "aqt.utils.askUser", return_value=False) as confirm:
                select_deck(None)._do_fill()
                assert confirm.call_count == 1
                assert not any(col.get_note(i)["Back"] for i in scoped.values())
                select_deck(col.decks.id("Demo_"))._do_fill()
                assert {name for name, nid in scoped.items() if col.get_note(nid)["Back"]} == {
                    "Demo_", "Demo_::Child"}
                col.undo()
                assert not any(col.get_note(i)["Back"] for i in scoped.values())
                fill = select_deck(1)
                fill._cb_overwrite.setChecked(True)
                fill._do_fill()
                assert confirm.call_count == 2 and col.get_note(other.id)["Back"] == "preserve me"
                confirm.return_value = True
                fill._do_fill()
                assert "dēmō" in col.get_note(other.id)["Back"]
                col.undo()
                assert col.get_note(other.id)["Back"] == "preserve me"
                assert col.get_note(note.id)["Back"] == ""
            print("Deck ID scope, subdecks, confirmation, overwrite and undo passed")
            with patch("mmdl.dict_lookup.MacOSDictionary", Dictionary), patch.object(
                    aqt.operations, "CollectionOp", Operation), patch.object(gui, "showInfo"):
                select_deck(1)._do_fill()
            assert "dēmō" in col.get_note(note.id)["Back"]
            assert col.get_note(other.id)["Back"] == "preserve me"
            col.undo()
            assert col.get_note(note.id)["Back"] == ""
            assert col.get_note(other.id)["Back"] == "preserve me"
            # Exercise the offline field path in the packaged editor and bulk tool.
            import struct
            import zlib
            from mmdl.structured_lookup import Index
            from mmdl.dictionary_sources import SOURCES
            from concurrent.futures import Future
            name = next(n for n, (_, _, sides) in SOURCES.items() if "es-en" in sides)
            xml = (b'<d:entry xmlns:d="http://www.apple.com/DTDs/DictionaryService-1.0.rng" '
                   b'id="s_test" d:title="sample"><span class="hwg"><span class="hw">sample</span>'
                   b'</span><span class="gramb"><span class="ps">noun</span><span class="semb">'
                   b'<span class="trg"><span class="trans">sample meaning</span></span>'
                   b'</span></span></d:entry>')
            record = struct.pack("<I", len(xml)) + xml
            packed = zlib.compress(record)
            block = struct.pack("<III", len(packed)+8, len(packed)+4, len(record)) + packed
            body = Path(temp) / "Body.data"
            body.write_bytes(bytes(64) + struct.pack("<I", len(block)+32) + bytes(28) + block)
            ready = Future()
            ready.set_result(Index(body, SOURCES[name][0]))
            conn.update(dict_name=name, profile="structured", direction="es-en",
                        parts=["definitions", "examples"])
            with patch("mmdl.structured_lookup.prepare", return_value=ready):
                edit = gui.ConnectionEditDialog(None, fields, conn)
                assert edit.get_connection() == conn
                edit._word.setText("sample")
                edit._preview_word()
                assert edit._preview.toPlainText() == "sample meaning"
                live = col.get_note(note.id)
                assert editor.on_editor_did_unfocus_field(False, live, 0)
                assert "sample meaning" in live["Back"]
                with patch("mmdl.dict_lookup.MacOSDictionary", Dictionary), patch.object(
                        aqt.operations, "CollectionOp", Operation), patch.object(gui, "showInfo"):
                    select_deck(1)._do_fill()
                assert col.get_note(note.id)["Back"] == live["Back"]
                assert col.get_note(other.id)["Back"] == "preserve me"
                col.undo()
                assert col.get_note(note.id)["Back"] == ""
                conn["parts"] = ["examples"]
                empty = col.get_note(note.id)
                assert not editor.on_editor_did_unfocus_field(False, empty, 0)
                assert empty["Back"] == ""
            print("Packaged setup, preview, auto-fill, bulk update and undo passed")
    finally:
        col.close()
