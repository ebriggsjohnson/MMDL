"""Top-level Anki dialogs for Fill Deck, Settings and managing dictionaries."""

from copy import deepcopy

from aqt import mw
from aqt.qt import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidgetItem, QPushButton, Qt, QVBoxLayout, QWidget,
)
from aqt.utils import showInfo, showWarning, tooltip

from .connection_dialog import (
    ConnectionEditDialog, FormatOptions, LanguageSetupDialog,
    available_dictionaries,
)
from .dictionary_metadata import display_languages, language_choices
from .fill import connections_for, fill_connection
from .widgets import dialog_buttons, dialog_layout, fit_combo, heading, two_line_list


# The packaged integration checks also use these dialogs through gui.
__all__ = ["SettingsDialog", "FillDeckDialog", "DictionaryManager", "ConnectionEditDialog",
           "LanguageSetupDialog", "FormatOptions"]


class FillDeckDialog(QDialog):
    """Apply saved connections to existing notes in one undoable operation."""

    def __init__(self, parent):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        self.setWindowTitle("MMDL — Fill Deck")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)

        blurb = QLabel(
            "Uses your saved connections. Existing text is kept unless you choose to overwrite it."
        )
        blurb.setWordWrap(True)
        blurb.setStyleSheet("color: gray;")
        layout.addWidget(blurb)

        form = QFormLayout()
        self._deck_combo = QComboBox()
        self._deck_combo.setMinimumWidth(300)
        self._deck_combo.setPlaceholderText("Choose a deck…")
        self._deck_combo.addItem("(whole collection)", None)
        for deck in sorted(mw.col.decks.all_names_and_ids(),
                           key=lambda d: d.name):
            self._deck_combo.addItem(deck.name, deck.id)
        self._deck_combo.setCurrentIndex(-1)
        form.addRow("Deck", self._deck_combo)
        layout.addLayout(form)

        self._cb_overwrite = QCheckBox("Overwrite existing text")
        layout.addWidget(self._cb_overwrite)

        buttons = QHBoxLayout()
        buttons.addStretch()
        self._btn_close = QPushButton("Close")
        self._btn_close.clicked.connect(self.reject)
        buttons.addWidget(self._btn_close)
        self._btn_fill = QPushButton("Fill")
        self._btn_fill.setEnabled(False)
        self._deck_combo.currentIndexChanged.connect(
            lambda index: self._btn_fill.setEnabled(index >= 0))
        self._btn_fill.setDefault(True)
        self._btn_fill.clicked.connect(self._do_fill)
        buttons.addWidget(self._btn_fill)
        layout.addLayout(buttons)

    def _note_ids(self) -> list[int]:
        """Every note in the chosen deck (or the whole collection)."""
        if self._deck_combo.currentIndex() < 0:
            return []
        deck_id = self._deck_combo.currentData()
        if deck_id is None:
            return list(mw.col.find_notes(""))
        # Deck names can include search wildcards or the special word "current".
        ids = mw.col.decks.deck_and_child_ids(deck_id)
        if not ids:
            return []
        return list(mw.col.find_notes(" OR ".join(f"did:{did}" for did in ids)))

    def _do_fill(self):
        from .editor import _cfg
        from .dict_lookup import MacOSDictionary
        from aqt.operations import CollectionOp

        note_ids = self._note_ids()
        if not note_ids:
            showWarning("No notes found there.")
            return
        cfg = _cfg()
        overwrite = self._cb_overwrite.isChecked()
        if overwrite or self._deck_combo.currentData() is None:
            from aqt.utils import askUser
            mode = "Replace existing answers where a lookup succeeds" if overwrite else "Fill empty answers"
            if not askUser(f"{mode} across {len(note_ids)} notes in {self._deck_combo.currentText()}?",
                           parent=self, defaultno=True):
                return
        filled = 0

        def operation(collection):
            nonlocal filled
            # The backend remembers its selected dictionary. Give the worker
            # its own instance so a simultaneous preview cannot change it.
            backend = MacOSDictionary()
            changed_notes = []
            for note_id in note_ids:
                note = collection.get_note(note_id)
                changed = False
                for connection in connections_for(cfg, note.note_type()["name"]):
                    if fill_connection(note, connection, backend, cfg, overwrite=overwrite):
                        changed = True
                if changed:
                    changed_notes.append(note)

            # Save once so Anki can undo the whole operation in a single step.
            filled = len(changed_notes)
            return collection.update_notes(changed_notes)

        def finished(changes):
            message = f"Filled {filled} of {len(note_ids)} notes."
            if filled:
                message += " You can undo this fill in Anki."
            showInfo(message)

        self.accept()
        CollectionOp(parent=mw, op=operation).success(finished).run_in_background()


class DictionaryManager(QDialog):
    def __init__(self, parent, catalog, settings):
        super().__init__(parent)
        self.setWindowTitle("Manage Dictionaries")
        self.resize(510, 520)
        layout = dialog_layout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search languages or dictionaries")
        self.search.setClearButtonEnabled(True)
        layout.addWidget(self.search)
        self.items = two_line_list(self, "Dictionaries")
        layout.addWidget(self.items, 1)
        self.empty = QLabel("Download dictionaries in Dictionary.app to get started.")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty, 1)
        for entry in catalog:
            name = entry["name"]
            languages = " – ".join(display_languages(entry))
            item = QListWidgetItem((languages + "\n" + name) if languages else name + "\n")
            item.setToolTip(name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            enabled = settings.get(name, {}).get("enabled", True)
            item.setCheckState(Qt.CheckState.Checked if enabled else Qt.CheckState.Unchecked)
            self.items.addItem(item)
        self.search.textChanged.connect(self._filter)
        self._filter("")
        dialog_buttons(self, layout, "Done", self.accept)

    def _filter(self, query):
        visible = False
        for i in range(self.items.count()):
            item = self.items.item(i)
            match = all(token in item.text().casefold() for token in query.casefold().split())
            item.setHidden(not match)
            visible |= match
        if self.items.count():
            self.empty.setText("No matching dictionaries")
        self.items.setVisible(visible)
        self.empty.setVisible(not visible)

    def apply_to(self, settings):
        for i in range(self.items.count()):
            item = self.items.item(i)
            name = item.data(Qt.ItemDataRole.UserRole)
            enabled = item.checkState() == Qt.CheckState.Checked
            if enabled != settings.get(name, {}).get("enabled", True):
                settings.setdefault(name, {})["enabled"] = enabled


class SettingsDialog(QDialog):
    """Stage edits to all note types and dictionary choices until Save."""

    def __init__(self, parent):
        super().__init__(parent)
        self._addon_name = __name__.split(".")[0]
        self._cfg = deepcopy(mw.addonManager.getConfig(self._addon_name) or {})
        self._active_model = None
        self._dictionaries = self._cfg.setdefault("dictionaries", {})
        self._connections: list[dict] = []
        self._catalog = available_dictionaries()
        self.setWindowTitle("MMDL Settings")
        self.resize(560, 472)
        layout = dialog_layout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("Note type"))
        self._model_combo = QComboBox()
        fit_combo(self._model_combo)
        models = sorted(mw.col.models.all_names_and_ids(), key=lambda m: m.name.casefold())
        for model in models:
            self._model_combo.addItem(model.name, model.id)
        selected = self._model_combo.findData(self._cfg.get("last_note_type"))
        if selected < 0:
            types = self._cfg.get("note_types", {})
            selected = next((i for i, m in enumerate(models)
                             if types.get(m.name, {}).get("connections")), 0)
        self._model_combo.setCurrentIndex(selected)
        self._model_combo.currentIndexChanged.connect(self._on_model_changed)
        row.addWidget(self._model_combo, 1)
        layout.addLayout(row)
        layout.addWidget(heading("Connections"))
        self._add_connection_list(layout)
        self._add_preferences(layout)
        self._on_model_changed()

    def _add_connection_list(self, layout):
        self._table = two_line_list(self, "Connections")
        self._table.itemActivated.connect(self._edit_connection)
        self._table.currentRowChanged.connect(self._select)
        layout.addWidget(self._table, 1)
        self._empty = QWidget()
        empty_layout = QVBoxLayout(self._empty)
        empty_layout.addStretch()
        title = heading("Choose where definitions go")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(title)
        hint = QLabel("Connect a word field to an answer field using a dictionary.")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setWordWrap(True)
        empty_layout.addWidget(hint)
        start = QPushButton("Add Connection…")
        start.clicked.connect(self._language_setup)
        empty_layout.addSpacing(8)
        empty_layout.addWidget(start, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addStretch()
        layout.addWidget(self._empty, 1)
        actions = QHBoxLayout()
        self._add = QPushButton("Add Connection…")
        self._add.setAutoDefault(False)
        self._add.clicked.connect(self._language_setup)
        actions.addWidget(self._add)
        actions.addStretch()
        self._btn_edit = QPushButton("Edit…")
        self._btn_edit.clicked.connect(self._edit_connection)
        actions.addWidget(self._btn_edit)
        self._btn_remove = QPushButton("Remove")
        self._btn_remove.clicked.connect(self._remove_connection)
        actions.addWidget(self._btn_remove)
        layout.addLayout(actions)

    def _add_preferences(self, layout):
        self._cb_auto = QCheckBox("Automatically fill definitions")
        self._cb_auto.setChecked(bool(self._cfg.get("auto_generate", True)))
        self._cb_overwrite = QCheckBox("Overwrite existing text")
        self._cb_overwrite.setChecked(bool(self._cfg.get("overwrite_existing", False)))
        layout.addWidget(self._cb_auto)
        layout.addWidget(self._cb_overwrite)
        bottom = QHBoxLayout()
        manage = QPushButton("Manage Dictionaries…")
        manage.setAutoDefault(False)
        manage.clicked.connect(self._manage)
        bottom.addWidget(manage)
        bottom.addStretch()
        dialog_buttons(self, bottom, "Save", self._save)
        layout.addLayout(bottom)

    def _manage(self):
        dialog = DictionaryManager(self, self._catalog, self._dictionaries)
        if dialog.exec():
            dialog.apply_to(self._dictionaries)
            self._refresh_table(self._table.currentRow())

    def _select(self, row):
        self._btn_edit.setEnabled(row >= 0)
        self._btn_remove.setEnabled(row >= 0)

    def _store_connections(self):
        # Qt already shows the new model when it sends the change signal.
        # Stage the edits under the previous name until the user clicks Save.
        if self._active_model:
            model = self._cfg.setdefault("note_types", {}).setdefault(self._active_model, {})
            model["connections"] = list(self._connections)

    def _field_names(self):
        model_id = self._model_combo.currentData()
        model = mw.col.models.get(model_id) if model_id else None
        return [f["name"] for f in model["flds"]] if model else []

    def _on_model_changed(self):
        self._store_connections()
        self._active_model = self._model_combo.currentText()
        model = self._cfg.get("note_types", {}).get(self._active_model, {})
        self._connections = list(model.get("connections", []))
        self._refresh_table()

    def _refresh_table(self, selected=-1):
        self._table.clear()
        names = {item["name"] for item in self._catalog}
        for conn in self._connections:
            title = f'{conn.get("input_field", "")} → {conn.get("output_field", "")}'
            name = conn.get("dict_name") or ""
            if name not in names:
                name = "Dictionary unavailable"
            elif not self._dictionaries.get(name, {}).get("enabled", True):
                name = "Disabled · " + name
            item = QListWidgetItem(title + "\n" + name)
            item.setToolTip(item.text())
            self._table.addItem(item)
        populated = bool(self._connections)
        self._table.setVisible(populated)
        self._empty.setVisible(not populated)
        for button in (self._add, self._btn_edit, self._btn_remove):
            button.setVisible(populated)
        self._table.setCurrentRow(selected)
        self._select(selected)

    def _language_setup(self):
        fields = self._field_names()
        if len(fields) < 2:
            showWarning("Choose a note type with separate word and answer fields.")
            return
        if not any(self._dictionaries.get(d["name"], {}).get("enabled", True) for d in self._catalog):
            showWarning("Enable a dictionary in Manage Dictionaries or download one in Dictionary.app.")
            return
        choices = language_choices(self._catalog, self._dictionaries)
        occupied = {c.get("output_field") for c in self._connections}
        dialog = LanguageSetupDialog(self, fields, self._dictionaries, choices, occupied)
        if dialog.exec():
            self._connections.append(dialog.get_connection())
            self._refresh_table(len(self._connections)-1)

    def _edit_connection(self):
        row = self._table.currentRow()
        if row < 0:
            return
        occupied = {c.get("output_field") for i, c in enumerate(self._connections) if i != row}
        dlg = ConnectionEditDialog(self, self._field_names(), self._connections[row],
                                   dictionaries=self._dictionaries, occupied=occupied)
        if dlg.exec():
            self._connections[row] = dlg.get_connection()
            self._refresh_table(row)

    def _remove_connection(self):
        row = self._table.currentRow()
        if row >= 0:
            self._connections.pop(row)
            self._refresh_table(min(row, len(self._connections)-1))

    def _save(self):
        self._store_connections()
        self._cfg["last_note_type"] = self._model_combo.currentData()
        self._cfg["auto_generate"] = self._cb_auto.isChecked()
        self._cfg["overwrite_existing"] = self._cb_overwrite.isChecked()
        mw.addonManager.writeConfig(self._addon_name, self._cfg)
        tooltip("Settings saved.", period=1200)
        self.accept()
