"""Choose a dictionary, map fields and preview the answer before saving."""

import re

from aqt.qt import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QTextEdit, QTimer, QVBoxLayout, QWidget,
)
from aqt.utils import showWarning

from .dictionary_metadata import (
    LANGUAGE_HINTS, dictionary_catalog, language_name, language_order, suggest_fields,
)
from .lookup import lookup_macos
from .packs import pack_for_dictionary, recommended_sources
from .profiles import available_profiles, connection_profiles, part_label, profile_parts
from .widgets import dialog_buttons, dialog_layout, fit_combo, heading


FIELD_MESSAGES = {
    "direction": "Choose a lookup direction.",
    "ambiguous": "No unique match for that word. Try the dictionary form.",
    "unsupported": "This entry contains an image. Try Whole entry.",
    "missing": "No matching article in this direction.",
}


def available_dictionaries():
    from . import _get_macos_dict
    backend = _get_macos_dict()
    if not backend:
        return []
    if hasattr(backend, "list_dictionary_details"):
        return dictionary_catalog(backend.list_dictionary_details())
    return dictionary_catalog([{"name": name, "language": "Not provided by dictionary"}
                               for name, _ in backend.list_dictionaries()])


def direction_labels(side):
    """Keep the script tag together in directions such as zh-Hant-en."""
    if side.startswith("zh-Hant-"):
        source, target = "zh-Hant", side.removeprefix("zh-Hant-")
    else:
        source, target = side.split("-", 1)
    return tuple(language_name("zh_CN" if code == "zh" else code)
                 for code in (source, target))


class FormatOptions(QWidget):
    """Format and optional field selection for one connection."""

    def __init__(self, dictionary_name, profile_id, parts, parent=None):
        super().__init__(parent)
        self.checks = {}
        layout = QVBoxLayout(self)
        self.combo = QComboBox()
        layout.addWidget(self.combo)
        self.summary = QLabel("Whole entry")
        layout.addWidget(self.summary)
        self._parts_layout = QGridLayout()
        layout.addLayout(self._parts_layout)
        self.combo.currentIndexChanged.connect(self._preset_changed)
        self.set_dictionary(dictionary_name, profile_id, parts)

    def set_dictionary(self, name, profile_id, parts):
        self._profiles = connection_profiles(name)
        self.combo.blockSignals(True)
        self.combo.clear()
        for pid, profile in self._profiles.items():
            label = "Choose fields" if pid == "xiandai_hanyu_sample" else profile["name"]
            self.combo.addItem(label, pid)
        index = self.combo.findData(profile_id)
        self.combo.setCurrentIndex(index if index >= 0 else 0)
        self.combo.blockSignals(False)
        self.combo.setVisible(len(self._profiles) > 1)
        self.summary.setVisible(len(self._profiles) == 1)
        self.set_parts(parts)

    def profile(self):
        return self._profiles[self.combo.currentData()]

    def parts(self):
        if self.profile().get("whole_entry"):
            return ["definitions"]
        return [part for part, checkbox in self.checks.items() if checkbox.isChecked()]

    def _preset_changed(self):
        fields = self.profile().get("fields")
        if fields:
            self.set_parts(["definitions", "examples", "example_translation"]
                           if "definitions" in fields else ["synonyms"])
        else:
            self.set_parts(["pronunciation", "definitions", "pos", "examples"])

    def set_parts(self, parts):
        while self._parts_layout.count():
            item = self._parts_layout.takeAt(0)
            item.widget().hide()
            item.widget().deleteLater()
        self.checks = {}
        if self.profile().get("whole_entry"):
            if self.profile().get("formatted"):
                self.summary.setText("Shows the opening text. Expand the rest on the card."
                                     if self.profile().get("compact") else
                                     "Long entries expand on the card.")
                self.summary.setWordWrap(True)
                self.summary.show()
                return
            self.summary.setText("Whole entry")
            self.summary.setVisible(self.combo.count() == 1)
            return
        if self.combo.currentData() == "structured":
            self.summary.setText("Only available fields are filled. Check the preview for your dictionary.")
            self.summary.setWordWrap(True)
            self.summary.show()
        elif self.combo.currentData() == "noad_respelling":
            self.summary.setText("Leaves the field blank when a single pronunciation is uncertain.")
            self.summary.show()
        elif self.combo.count() > 1:
            self.summary.hide()
        labels = self.profile().get("fields", {})
        if "reading" in parts and "definition_reading" in labels:
            parts = set(parts) | {"definition_reading", "example_reading"}
        for index, part in enumerate(labels or profile_parts(self.profile())):
            label = labels.get(part, part_label(part))
            checkbox = QCheckBox(label)
            checkbox.setChecked(part in parts)
            self.checks[part] = checkbox
            self._parts_layout.addWidget(checkbox, index // 3, index % 3)


class ConnectionEditDialog(QDialog):
    """Edit one field mapping. Nothing is written until Settings is saved."""

    def __init__(self, parent, field_names, connection=None, dictionaries=None, occupied=()):
        super().__init__(parent)
        self._dictionaries = dictionaries or {}
        conn = connection or {}
        self._field_names = field_names
        self._occupied = set(occupied)
        self._original_output = conn.get("output_field")
        self.setWindowTitle("Edit Connection" if connection else "Add Connection")
        self.resize(560, 540)
        layout = dialog_layout(self)
        self._language = None  # Guided setup adds the language selector later.
        self._add_fields(layout, conn)
        self._add_format(conn)
        self._add_preview(layout)
        title = "Done" if connection else "Add Connection"
        self._save_button = dialog_buttons(self, layout, title, self._save)
        # Return in the sample field should preview without accepting the sheet.
        self._save_button.setDefault(False)
        self._save_button.setAutoDefault(False)
        self._format_changed()
        QWidget.setTabOrder(self._dictionary, self._input)
        QWidget.setTabOrder(self._input, self._output)
        QWidget.setTabOrder(self._output, self.options.combo)

    def _add_fields(self, layout, conn):
        field_names = self._field_names
        self._form = form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setVerticalSpacing(10)
        self._input = QComboBox()
        self._output = QComboBox()
        self._dictionary = QComboBox()
        for combo in (self._input, self._output, self._dictionary):
            fit_combo(combo)
        self._output.addItems(field_names)
        self._input.addItems(field_names)
        if len(field_names) > 1:
            self._output.setCurrentIndex(1)
        for combo, key in ((self._input, "input_field"), (self._output, "output_field")):
            if conn.get(key):
                if conn[key] not in field_names:
                    combo.addItem(conn[key])
                combo.setCurrentText(conn[key])
        saved_name = conn.get("dict_name") or ""
        self._catalog = available_dictionaries()
        self._names = list(dict.fromkeys(
            item["name"] for item in self._catalog
            if self._dictionaries.get(item["name"], {}).get("enabled", True)
            or item["name"] == saved_name
        ))
        for name in self._names:
            self._dictionary.addItem(name, name)
        if conn:
            # An uninstalled source must never turn into the first item in the list.
            self._dictionary.setCurrentIndex(self._dictionary.findData(saved_name))
            if self._dictionary.currentIndex() < 0:
                self._dictionary.insertItem(0, "Unavailable — choose a replacement", saved_name)
                self._dictionary.setCurrentIndex(0)
                self._dictionary.model().item(0).setEnabled(False)
        form.addRow("Dictionary", self._dictionary)
        form.addRow("Word field", self._input)
        form.addRow("Answer field", self._output)
        layout.addLayout(form)

    def _add_format(self, conn):
        defaults = self._format_defaults()
        self.options = FormatOptions(self._dictionary.currentData() or "",
                                     conn.get("profile") or defaults["profile"],
                                     conn.get("parts", defaults["parts"]))
        fit_combo(self.options.combo)
        self.options.layout().setContentsMargins(0, 0, 0, 0)
        self._direction = QComboBox()
        self._saved_direction = conn.get("direction")
        self._form.addRow("Format", self.options)
        self._form.addRow(self._direction)
        self._dictionary.currentIndexChanged.connect(self._dictionary_changed)

    def _add_preview(self, layout):
        row = QHBoxLayout()
        row.addWidget(heading("Preview"))
        self._word = QLineEdit()
        self._word.setClearButtonEnabled(True)
        self._word.setPlaceholderText("Try a word")
        self._word.returnPressed.connect(self._preview_word)
        row.addWidget(self._word, 1)
        layout.addLayout(row)
        self._preview = QTextEdit()
        self._preview.setReadOnly(True)
        self._preview.setMinimumHeight(110)
        self._preview.document().setDocumentMargin(12)
        self._preview.setPlaceholderText("Enter a word to preview the answer.")
        layout.addWidget(self._preview, 1)
        self._retry = QTimer(self)
        self._retry.setSingleShot(True)
        self._retry.timeout.connect(self._preview_word)
        self._word.textEdited.connect(self._schedule_preview)
        self._direction.currentIndexChanged.connect(self._preview_word)
        self.options.combo.currentIndexChanged.connect(self._format_changed)

    def _schedule_preview(self):
        self._preview.clear()
        self._retry.start(300)

    def _format_changed(self):
        # Rebuilding the combo emits selection changes. Preview once, after
        # both the direction and the available checkboxes match the new format.
        self._direction.blockSignals(True)
        self._direction.clear()
        sides = self.options.profile().get("directions", ())
        if len(sides) > 1:
            self._direction.addItem("Choose lookup direction…", None)
        for side in sides:
            source, target = direction_labels(side)
            self._direction.addItem(f"{source} → {target}", side)
            suggested = self._language is not None and self._language.currentData() == source
            if self._saved_direction == side or suggested:
                self._direction.setCurrentIndex(self._direction.count() - 1)
        for check in self.options.checks.values():
            if not check.property("previewConnected"):
                check.toggled.connect(self._preview_word)
                check.setProperty("previewConnected", True)
        self._dictionary.setToolTip(self._dictionary.currentText())
        self._direction.setVisible(bool(sides))
        self._direction.blockSignals(False)
        self._preview.clear()
        self._preview_word()

    def _format_defaults(self):
        name = self._dictionary.currentData() or ""
        pack = pack_for_dictionary(name)
        settings = self._dictionaries.get(name, {})
        profile_id = settings.get("profile", pack["profile"])
        if (self._language is not None and self._language.currentData() != "manual"
                and name and "profile" not in settings
                and pack["profile"] == "whole_entry"):
            return {"profile": "formatted", "parts": ["definitions"]}
        if profile_id not in available_profiles(name):
            return {"profile": pack["profile"], "parts": pack["parts"]}
        return {"profile": profile_id, "parts": settings.get("parts", pack["parts"])}

    def _dictionary_changed(self):
        self._saved_direction = None
        defaults = self._format_defaults()
        self.options.set_dictionary(self._dictionary.currentData() or "",
                                    defaults["profile"], defaults["parts"])
        self._format_changed()

    def _show_preview(self, html):
        # QTextEdit cannot expand <details>. Keep this workaround out of saved cards.
        profile = self.options.profile()
        if profile.get("compact") and "<details>" in html:
            html = html.split("<details>", 1)[0] + "<div><i>More on card…</i></div></div>"
        elif profile.get("formatted"):
            html = re.sub(r"<summary[^>]*>.*?</summary>", "", html)

        # Saved cards keep their own colors. The editor follows Anki's palette.
        if self._preview.palette().base().color().lightness() < 128:
            html = re.sub(r'(?<=color:)#(?:555|666|888)(?=;)', "#bababa", html)
            html = re.sub(r'(?<=color:)#(?:2a7ae2|3485c6)(?=;)', "#72baff", html)
        self._preview.setHtml(html)

    def _preview_word(self):
        from . import _get_macos_dict
        from .structured_lookup import lookup, Pending
        self._retry.stop()
        word = self._word.text().strip()
        if not word or not self._dictionary.currentData():
            self._preview.clear()
            return
        backend = _get_macos_dict()
        if not backend:
            self._preview.setPlainText("macOS dictionaries are unavailable.")
            return
        try:
            name = self._dictionary.currentData()
            parts = set(self.options.parts())
            profile_id = self.options.combo.currentData()
            if profile_id == "structured":
                direction = self._direction.currentData() or ""
                html, status = lookup(backend, name, word, parts, direction)
                if not html:
                    self._preview.setPlainText(FIELD_MESSAGES.get(status, "No text for those fields. Try another selection."))
                    return
            else:
                html = lookup_macos(word, backend, parts, name, self.options.profile())
                if not html:
                    message = ("No single respelling found. Try Whole entry."
                               if profile_id == "noad_respelling" else "No entry found.")
                    self._preview.setPlainText(message)
                    return
            self._show_preview(html)
        except Pending:
            self._preview.setPlainText("Preparing the dictionary…")
            self._retry.start(200)
        except Exception as error:
            self._preview.setPlainText(f"Lookup failed: {error}")

    def _save(self):
        if self.options.profile().get("directions") and not self._direction.currentData():
            showWarning("Choose the lookup direction.")
            return
        if not self._dictionary.currentData() or not self._dictionary.model().item(
                self._dictionary.currentIndex()).isEnabled():
            showWarning("Enable a dictionary in Dictionary.app and reopen Settings.")
            return
        if self._input.currentText() not in self._field_names or self._output.currentText() not in self._field_names:
            showWarning("Select input and output fields that exist in this note type.")
            return
        if self._input.currentText() == self._output.currentText():
            showWarning("Choose different input and output fields.")
            return
        if not self.options.parts():
            showWarning("Select at least one output part.")
            return
        target = self._output.currentText()
        if target != self._original_output and target in self._occupied:
            # Preserve deliberate fallback chains, but make their order explicit.
            from aqt.utils import askUser
            if not askUser(
                f"Another connection fills {target}. If both run, the first successful "
                "lookup fills an empty field. With overwrite enabled, the last successful "
                "lookup wins. Use this answer field anyway?",
                parent=self, defaultno=True,
            ):
                return
        self.accept()

    def get_connection(self):
        direction = self._direction.currentData()
        connection = {
            "dict_name": self._dictionary.currentData(),
            "input_field": self._input.currentText(),
            "output_field": self._output.currentText(),
            "profile": self.options.combo.currentData(),
            "parts": self.options.parts(),
        }
        if direction:
            connection["direction"] = direction
        return connection


class LanguageSetupDialog(ConnectionEditDialog):
    """Suggest a connection using downloaded dictionaries and preview it locally."""

    def __init__(self, parent, fields, dictionaries, choices, occupied=()):
        super().__init__(parent, fields, dictionaries=dictionaries, occupied=occupied)
        self._choices = choices
        self._language = QComboBox()
        self._target = QComboBox()
        fit_combo(self._language)
        fit_combo(self._target)
        self._language.addItem("Choose a language…", None)
        for language in sorted(choices, key=language_order):
            self._language.addItem(language, language)
        if choices:
            self._language.insertSeparator(self._language.count())
        self._language.addItem("Choose dictionary directly…", "manual")
        self._form.insertRow(0, "Learning", self._language)
        self._form.insertRow(1, "Definitions in", self._target)
        QWidget.setTabOrder(self._language, self._target)
        QWidget.setTabOrder(self._target, self._dictionary)
        self._language.setFocus()
        for box, suggestion in zip((self._input, self._output), suggest_fields(fields)):
            if box is self._output and suggestion in self._occupied:
                suggestion = None
            box.setCurrentIndex(box.findText(suggestion) if suggestion else -1)
            box.setPlaceholderText("Choose a field…")
        self._language.currentIndexChanged.connect(self._change_language)
        self._target.currentIndexChanged.connect(self._choose_dictionary)
        if not choices:
            self._language.setCurrentIndex(self._language.findData("manual"))
        else:
            self._change_language()

    def _change_language(self):
        source = self._language.currentData()
        targets = self._choices.get(source, {})
        self._target.blockSignals(True)
        self._target.clear()
        if len(targets) > 1:
            self._target.addItem("Choose a language…", None)
        for target in sorted(targets, key=lambda name: (name != "English", language_order(name))):
            self._target.addItem(target, target)
        self._target.blockSignals(False)
        self._target.setEnabled(bool(targets))
        # Hide both widgets explicitly for versions of Qt without setRowVisible.
        self._form.labelForField(self._target).setVisible(source != "manual")
        self._target.setVisible(source != "manual")
        self._word.setText(LANGUAGE_HINTS.get(source, ("", ""))[1])
        self._choose_dictionary()

    def _choose_dictionary(self):
        source = self._language.currentData()
        names = self._choices.get(source, {}).get(self._target.currentData(), [])
        self._dictionary.blockSignals(True)
        self._dictionary.clear()
        for name in self._names if source == "manual" else recommended_sources(names):
            self._dictionary.addItem(name, name)
        ready = bool(self._dictionary.count())
        self._dictionary.setEnabled(ready)
        self._save_button.setEnabled(ready)
        self.options.setEnabled(ready)
        self._word.setEnabled(ready)
        self._dictionary.blockSignals(False)
        self._dictionary_changed()

    def _save(self):
        if not self._dictionary.currentData():
            showWarning("Choose your language and the language for definitions.")
            return
        if self._language.currentData() != "manual" and self._output.currentText() in self._occupied:
            showWarning("Another connection fills that field. Choose a different answer field.")
            return
        super()._save()
