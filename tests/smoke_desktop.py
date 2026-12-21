"""Optional end-to-end check using Anki Desktop and a downloaded French–English dictionary."""
import importlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import traceback
from zipfile import ZipFile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu"
import anki.lang
import aqt
import aqt.main
from aqt.qt import QTimer, Qt
from PyQt6.QtTest import QTest

PACKAGE = "123456789"


def check_book(web, enabled):
    result = []
    web.evalWithCallback("""
        (() => {
            const b = document.getElementById('mmdl_toggle');
            const slash = b.querySelector('.mmdl-slash');
            return [!!b.getClientRects().length, b.classList.contains('active'),
                    b.getAttribute('aria-pressed'), getComputedStyle(slash).display !== 'none',
                    b.title.includes('resume'), b.title.includes('all note types')];
        })()
    """, result.append)
    yield 300
    assert result == [[True, enabled, str(enabled).lower(), not enabled, not enabled, True]], result


def check(mw, base):
    yield 2300
    assert Path(mw.pm.base).samefile(base) and mw.col.note_count() == 0
    expected = base / "addons21" / PACKAGE / "__init__.py"
    assert Path(sys.modules[PACKAGE].__file__).samefile(expected)
    assert "MMDL" in [a.text() for a in mw.form.menubar.actions()]
    gui = importlib.import_module(PACKAGE + ".gui")
    metadata = importlib.import_module(PACKAGE + ".dictionary_metadata")
    settings = gui.SettingsDialog(mw)
    assert settings._model_combo.currentText() == "Basic" and not settings._connections
    choices = metadata.language_choices(settings._catalog, settings._dictionaries)
    assert "English" in choices.get("French", {}), "Download the French–English dictionary first"
    setup = gui.LanguageSetupDialog(settings, ["Front", "Back"], settings._dictionaries, choices)
    setup._language.setCurrentIndex(setup._language.findData("French"))
    setup._target.setCurrentIndex(setup._target.findData("English"))
    setup._word.setText("temps")
    setup._preview_word()
    assert len(setup._preview.toPlainText()) > 1000
    setup._save()
    assert setup.result()
    settings._connections.append(setup.get_connection())
    settings._save()
    yield 500
    assert gui.SettingsDialog(mw)._connections == [setup.get_connection()]

    # A field refresh after auto-fill can erase Anki's duplicate warning.
    prior = mw.col.new_note(mw.col.models.by_name("Basic"))
    prior["Front"] = "temps"
    mw.col.add_note(prior, mw.col.decks.id("Default"))
    add = aqt.dialogs.open("AddCards", mw)
    yield 1300
    web = add.editor.web
    add.activateWindow()
    add.windowHandle().requestActivate()
    yield 700
    web.setFocus()
    add.editor.loadNote(focusTo=0)
    yield 600
    assert web.focusProxy().hasFocus(), "Test editor could not acquire focus"
    yield from check_book(web, True)
    toggle = "document.getElementById('mmdl_toggle').click()"
    web.eval(toggle)
    yield 400
    yield from check_book(web, False)
    assert not gui.SettingsDialog(mw)._cb_auto.isChecked()
    web.eval("document.execCommand('insertText',false,'temps')")
    yield 400
    QTest.keyClick(web.focusProxy(), Qt.Key.Key_Tab)
    yield 800
    assert add.editor.note["Front"] == "temps" and not add.editor.note["Back"]
    web.eval(toggle)
    yield 400
    yield from check_book(web, True)
    assert gui.SettingsDialog(mw)._cb_auto.isChecked()
    print("Book button, paused Tab, saved setting and resume passed")
    add.editor.note["Front"] = ""
    add.editor.loadNote(focusTo=0)
    yield 600
    web.eval("document.execCommand('insertText',false,'temps')")
    yield 400
    QTest.keyClick(web.focusProxy(), Qt.Key.Key_Tab)
    yield 1600
    assert add.editor.note["Front"] == "temps" and "<details>" in add.editor.note["Back"]
    duplicate = []
    # The field border uses different CSS across versions. Both show a link.
    web.evalWithCallback(
        "!!document.querySelector('.duplicate-link')?.getClientRects().length",
        duplicate.append,
    )
    yield 400
    assert duplicate == [True], "Missing duplicate warning after Tab-to-fill"
    mw.col.remove_notes([prior.id])
    add.add_current_note()
    yield 1100
    # The same toolbar is reused when switching to an unconfigured note type.
    add.editor.set_note(mw.col.new_note(mw.col.models.by_name("Cloze")))
    yield 600
    visible = []
    web.evalWithCallback("!!document.getElementById('mmdl_toggle').getClientRects().length",
                         visible.append)
    yield 300
    assert visible == [False], visible
    add.editor.set_note(mw.col.new_note(mw.col.models.by_name("Basic")))
    yield 600
    yield from check_book(web, True)
    print("Book hidden on unconnected note type and restored on Basic")
    add.close()
    yield 500
    assert mw.col.note_count() == 1
    mw.moveToState("review")
    yield 1200
    mw.reviewer._showAnswer()
    yield 750
    result = []
    mw.web.evalWithCallback(
        "(()=>{const d=document.querySelector('details'); d.querySelector('summary').click();"
        "return d.open && d.textContent.length>1000})()", result.append)
    yield 500
    assert result == [True]
    print("Saved settings, Tab-to-fill, duplicate warning, card creation and Show more passed")

    mw.moveToState("deckBrowser")
    yield 800
    # Pausing the editor must not turn off an explicit Fill Deck request.
    settings = gui.SettingsDialog(mw)
    settings._cb_auto.setChecked(False)
    settings._save()
    model = mw.col.models.by_name("Basic")
    saved = {}
    for name, word in [("Demo_", "eau"), ("Demo_::Child", "arbre"), ("Demo1", "fromage")]:
        note = mw.col.new_note(model)
        note["Front"] = word
        mw.col.add_note(note, mw.col.decks.id(name))
        saved[name] = note.id
    dialog = gui.FillDeckDialog(mw)
    dialog._deck_combo.setCurrentIndex(dialog._deck_combo.findData(mw.col.decks.id("Demo_")))
    messages = []
    gui.showInfo = messages.append
    dialog._do_fill()
    for _ in range(100):
        if messages:
            break
        yield 200
    assert messages and "Filled 2 of 2" in messages[0]
    filled = {name for name, nid in saved.items() if mw.col.get_note(nid)["Back"]}
    assert filled == {"Demo_", "Demo_::Child"}
    mw.col.undo()
    assert not any(mw.col.get_note(nid)["Back"] for nid in saved.values())
    print("Background bulk fill, scope and undo passed")


def main(base):
    folder = base / "addons21" / PACKAGE
    with ZipFile(sys.argv[1]) as archive:
        archive.extractall(folder)
    (folder / "meta.json").write_text(json.dumps(dict(name="MMDL", disabled=False)))
    # Keep startup separate from running Anki instances and use a new configuration.
    aqt.AnkiApp.KEY = "mmdl-test-" + base.name
    anki.lang.set_lang("en_US")
    pm = aqt.ProfileManager(base)
    pm.setupMeta()
    pm.setLang("en_US")
    pm.create("MMDL Test")
    pm.db.close()
    # Avoid update prompts in this disposable instance on both old and new Anki.
    for method in ("setup_auto_update", "setupAutoUpdate", "maybe_check_for_addon_updates"):
        if hasattr(aqt.main.AnkiQt, method):
            setattr(aqt.main.AnkiQt, method, lambda *args, **kwargs: None)
    app = aqt._run(["anki", "-b", str(base), "-p", "MMDL Test"], exec=False)
    steps = check(aqt.mw, base)
    passed = False

    def tick():
        nonlocal passed
        try:
            QTimer.singleShot(next(steps), tick)
        except StopIteration:
            passed = True
            aqt.mw.close()
        except Exception:
            traceback.print_exc()
            app.exit(1)

    QTimer.singleShot(200, tick)
    QTimer.singleShot(52000, lambda: app.exit(2))
    status = app.exec()
    if status or not passed:
        raise SystemExit(status or 1)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="mmdl-test-") as temp:
        main(Path(temp))
