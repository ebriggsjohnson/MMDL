"""Optional real-Qt smoke test; no Anki collection is opened or modified.

Install PyQt6 in a development environment, then run this script directly.
Screenshots are written under datasets/release/.
"""
from copy import deepcopy
import importlib
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6 import QtCore, QtGui, QtWidgets

ROOT = Path(__file__).resolve().parents[1]
shots = ROOT / "datasets" / "release"
shots.mkdir(parents=True, exist_ok=True)
app = QtWidgets.QApplication([])
parent = QtWidgets.QWidget()
configs = {
    "smoke_core": {"note_types": {
        "Vocabulary": {"connections": []},
    }},
}
models = {
    1: {"name": "Vocabulary", "flds": [{"name": name} for name in ["Front", "Definition"]]},
    2: {"name": "Words", "flds": [{"name": name} for name in ["Word", "Meaning"]]},
}


def save(name, config):
    configs[name] = deepcopy(config)


mw = SimpleNamespace(
    addonManager=SimpleNamespace(getConfig=lambda name: deepcopy(configs[name]), writeConfig=save),
    col=SimpleNamespace(models=SimpleNamespace(
        all_names_and_ids=lambda: [SimpleNamespace(name=model["name"], id=id) for id, model in models.items()],
        get=lambda id: models[id],
    )),
)
errors = []
aqt = ModuleType("aqt")
aqt.mw = mw
qt = ModuleType("aqt.qt")
for module in [QtCore, QtGui, QtWidgets]:
    for name in dir(module):
        setattr(qt, name, getattr(module, name))
utils = ModuleType("aqt.utils")
utils.showInfo = lambda *args, **kwargs: None
utils.tooltip = lambda *args, **kwargs: None
utils.showWarning = lambda message: errors.append(message)
sys.modules.update({"aqt": aqt, "aqt.qt": qt, "aqt.utils": utils,
                    "aqt.operations": SimpleNamespace(CollectionOp=object)})


def package(name, path):
    module = ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module
    return module


core = package("smoke_core", ROOT)
core._get_macos_dict = lambda: SimpleNamespace(
    list_dictionaries=lambda: [("现代汉语规范词典", "Chinese"), ("Test dictionary", "Test")],
    list_dictionary_details=lambda: [
        {"name": "现代汉语规范词典", "language": "Chinese (Simplified)"},
        {"name": "Test dictionary", "language": "English"},
    ],
)
core_gui = importlib.import_module("smoke_core.gui")
settings = core_gui.SettingsDialog(parent)
settings.show()
app.processEvents()
settings.grab().save(str(shots / "settings.png"))
assert settings._connections == []
route = {"dict_name": "Test dictionary",
         "input_field": "Front", "output_field": "Definition", "parts": ["definitions"]}
settings._connections.append(route)
settings._model_combo.setCurrentIndex(1)
settings._connections = []
settings._model_combo.setCurrentIndex(0)
assert settings._connections == [route]
settings._save()
assert configs["smoke_core"]["note_types"]["Words"]["connections"] == []
assert configs["smoke_core"]["note_types"]["Vocabulary"]["connections"] == [route]

connection = core_gui.ConnectionEditDialog(parent, ["Front", "Definition"])
connection._dictionary.setCurrentIndex(connection._dictionary.findData("现代汉语规范词典"))
assert connection.options.combo.currentData() == "xiandai_hanyu_sample"
assert "examples" in connection.options.parts()
connection._dictionary.setCurrentIndex(connection._dictionary.findData("Test dictionary"))
assert connection.options.combo.currentData() == "whole_entry"
assert connection.options.parts() == ["definitions"]
connection.show()
app.processEvents()
connection.grab().save(str(shots / "connection.png"))
connection._save()
assert connection.result() == QtWidgets.QDialog.DialogCode.Accepted

assert connection.options.combo.count() == 3
assert connection.options.combo.currentData() == "whole_entry"
print("MMDL settings and curated presets passed.")

backend = core._get_macos_dict()
backend.select_dictionary = lambda name: None
backend.lookup = lambda word: word + " synthetic entry"
core._get_macos_dict = lambda: backend
guided = core_gui.LanguageSetupDialog(parent, ["Definition", "Front"], {},
    {"English": {"English": ["Test dictionary"], "French": ["Other"]}})
guided._language.setCurrentIndex(1)
assert guided._dictionary.currentIndex() == -1
guided._target.setCurrentIndex(guided._target.findData("English"))
assert guided.options.combo.currentData() == "formatted"
assert guided._preview.toPlainText() == "book synthetic entry"
assert guided._input.currentText() == "Front" and guided._output.currentText() == "Definition"
backend.lookup = lambda word: word + " noun a volume ▸ an example"
guided.options.combo.setCurrentIndex(guided.options.combo.findData("compact"))
assert guided.get_connection()["profile"] == "compact"
assert "a volume" in guided._preview.toPlainText() and "an example" not in guided._preview.toPlainText()
guided.options.combo.setCurrentIndex(guided.options.combo.findData("formatted"))
assert "an example" in guided._preview.toPlainText()
guided.show()
app.processEvents()
guided.grab().save(str(shots / "language.png"))
guided.reject()
assert not guided.result()

# Disabling a dictionary should leave the connection's format intact.
before = deepcopy(configs["smoke_core"])
settings = core_gui.SettingsDialog(parent)
assert settings._model_combo.currentText() == "Vocabulary"
assert settings._table.item(0).text() == "Front → Definition\nTest dictionary"
settings._connections[0]["profile"] = "compact"
manager = core_gui.DictionaryManager(settings, settings._catalog, settings._dictionaries)
manager.search.setText("english test")
visible = [manager.items.item(i) for i in range(manager.items.count())
           if not manager.items.item(i).isHidden()]
assert len(visible) == 1
visible[0].setCheckState(QtCore.Qt.CheckState.Unchecked)
manager.search.setText("no result")
assert not manager.empty.isHidden()
manager.apply_to(settings._dictionaries)
assert settings._dictionaries["Test dictionary"] == {"enabled": False}
assert settings._connections[0]["profile"] == "compact"
settings.reject()
assert configs["smoke_core"] == before

settings = core_gui.SettingsDialog(parent)
settings._model_combo.setCurrentIndex(1)
settings._save()
assert core_gui.SettingsDialog(parent)._model_combo.currentText() == "Words"
manual = core_gui.LanguageSetupDialog(parent, ["Front", "Back"], {}, {})
manual._dictionary.setCurrentIndex(manual._dictionary.findData("Test dictionary"))
assert manual.options.combo.currentData() == "whole_entry"
saved = core_gui.ConnectionEditDialog(parent, ["Front", "Definition"], dict(route, profile="compact"))
assert saved.options.combo.currentData() == "compact"
assert manual._language.currentData() == "manual"
assert manual._target.isHidden() and manual._form.labelForField(manual._target).isHidden()
guided._language.setCurrentIndex(guided._language.findData("manual"))
assert guided._target.isHidden()
guided._language.setCurrentIndex(guided._language.findData("English"))
assert not guided._target.isHidden() and not guided._form.labelForField(guided._target).isHidden()
assert not guided._save_button.isEnabled()
missing = core_gui.ConnectionEditDialog(parent, ["Front", "Definition"],
                                         dict(route, dict_name="Removed dictionary"))
assert missing._dictionary.currentData() == "Removed dictionary"
assert not missing._dictionary.model().item(missing._dictionary.currentIndex()).isEnabled()
missing._save()
assert not missing.result()
assert errors.pop() == "Enable a dictionary in Dictionary.app and reopen Settings."
assert not errors, errors
print("Search, disabled sources, manual setup, cancel and last note type passed.")


# Rejecting a new overlap leaves the dialog open. Existing overlaps remain editable.
utils.askUser = Mock(return_value=False)
overlap = core_gui.LanguageSetupDialog(parent, ["Front", "Back"], {}, {}, occupied={"Back"})
overlap._output.setCurrentText("Back")
overlap._save()
assert not overlap.result() and utils.askUser.call_args.kwargs["defaultno"]
utils.askUser.return_value = True
overlap._save()
assert overlap.result()

utils.askUser.reset_mock()
utils.askUser.return_value = False
edit = core_gui.ConnectionEditDialog(parent, ["Front", "Definition", "Other"],
                                      route, occupied={"Definition", "Other"})
edit._output.setCurrentText("Other")
edit._save()
assert not edit.result() and utils.askUser.call_count == 1
edit._output.setCurrentText("Definition")
edit._save()
assert edit.result() and utils.askUser.call_count == 1
print("New overlap confirmation and existing mappings passed.")
