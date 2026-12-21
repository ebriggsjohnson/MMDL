"""Anki editor hooks for automatic fill, the book button and duplicate display."""

import json
import logging
import weakref

from aqt import gui_hooks, mw
from aqt.utils import tooltip

from .fill import connections_for, fill_connection

_logger = logging.getLogger("mmdl")
# AnkiWeb installs add-ons in numbered folders. Use the actual package name.
_ADDON = __name__.split(".")[0]


def _cfg() -> dict:
    """Anki merges config.json with the user's saved settings."""
    return mw.addonManager.getConfig(_ADDON) or {}


def is_auto_enabled() -> bool:
    return bool(_cfg().get("auto_generate", True))


def set_auto_enabled(enabled: bool):
    config = _cfg()
    config["auto_generate"] = bool(enabled)
    mw.addonManager.writeConfig(_ADDON, config)


def on_editor_did_unfocus_field(changed_by_user: bool, note, current_field_idx: int) -> bool:
    """Run connections for the field the user just left."""
    config = _cfg()
    if not config.get("auto_generate", True):
        return changed_by_user

    model = note.note_type()
    if not model or not 0 <= current_field_idx < len(model["flds"]):
        return changed_by_user

    field = model["flds"][current_field_idx]["name"]
    connections = connections_for(config, model["name"])
    triggered = [c for c in connections if c.get("input_field") == field]
    if not triggered:
        return changed_by_user

    from . import _get_macos_dict
    from .structured_lookup import Pending

    backend = _get_macos_dict()
    overwrite = config.get("overwrite_existing", False)
    # Anki passes along the previous hook's result. Preserve it and still run
    # every connection, even after an earlier one has filled an answer.
    changed = changed_by_user
    for connection in triggered:
        try:
            if fill_connection(note, connection, backend, config, overwrite=overwrite):
                changed = True
        except Pending:
            tooltip("Preparing the dictionary. Leave the word field again in a moment.")
        except Exception:
            # Keep one failing dictionary from disabling the other connections.
            _logger.exception("Lookup failed in %s", connection.get("dict_name"))
    return changed


_BUTTON_ID = "mmdl_toggle"
_editors: "weakref.WeakSet" = weakref.WeakSet()

# Use the toolbar's own text color in both light and dark themes.
_BOOK = """<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"
    style="display:block;pointer-events:none" fill="none" stroke="currentColor"
    stroke-width="2" stroke-linejoin="round" stroke-linecap="round">
    <path d="M12 6Q7 3 2 4.5V19Q7 17.5 12 20.5Q17 17.5 22 19V4.5Q17 3 12 6V20.5"/>
    <path class="mmdl-slash" d="M2 2L22 22" stroke-width="2.6" display="none"/>
</svg>"""


def _on_toggle_clicked(editor):
    new_state = not is_auto_enabled()
    set_auto_enabled(new_state)
    refresh_buttons()
    state = "on" if new_state else "paused"
    tooltip(f"Dictionary auto-fill {state} for all note types.", period=1600)


def refresh_buttons():
    """One saved switch controls every open editor, including Browse."""
    for editor in list(_editors):
        if getattr(editor, "web", None) is not None:
            _sync_button_state(editor)


def _sync_button_state(editor):
    # A window can close while another editor is changing the switch.
    try:
        _update_book(editor)
    except RuntimeError:
        _logger.debug("Editor closed during toolbar update", exc_info=True)


def _update_book(editor):
    config = _cfg()
    model = editor.note.note_type() if editor.note is not None else None
    visible = bool(model and connections_for(config, model["name"]))
    enabled = bool(config.get("auto_generate", True))
    # Anki's built-in toggle tracks clicks per editor. Drive the active class
    # from the shared setting instead, including changes made in Settings.
    editor.web.eval(
        f"""
        (() => {{
            const btn = document.getElementById('{_BUTTON_ID}');
            if (!btn) return;
            const enabled = {json.dumps(enabled)};
            btn.style.display = {json.dumps(visible)} ? '' : 'none';
            btn.classList.toggle('active', enabled);
            btn.setAttribute('aria-pressed', String(enabled));
            btn.setAttribute('aria-label', 'Dictionary auto-fill for all note types');
            btn.title = enabled
                ? 'Dictionary auto-fill is on. Click to pause for all note types.'
                : 'Dictionary auto-fill is paused. Click to resume for all note types.';
            btn.querySelector('.mmdl-slash').setAttribute('display', enabled ? 'none' : 'inline');
        }})();
        """
    )


def on_editor_did_init_buttons(buttons, editor):
    btn = editor.addButton(
        icon=None,
        cmd=_BUTTON_ID,
        func=_on_toggle_clicked,
        tip="Dictionary auto-fill for all note types",
        label=_BOOK,
        id=_BUTTON_ID,
        toggleable=False,
        disables=False,
    )
    buttons.append(btn)


# ------------------------------------------------------------------ #
#  Duplicate-border fix                                                #
# ------------------------------------------------------------------ #
#
# Anki checks for duplicates in the background after each keystroke, blur
# and note reload. When add-ons (MMDL, Chinese Support) fill fields on blur,
# the editor reloads the note, and several checks are in flight at once.
# Whichever result lands last wins, and a stale "not a duplicate" result can
# clear the red border. We add one final, synchronous check shortly after
# the last editor event so the border always reflects the current note.

_RECHECK_DELAY_MS = 400
_timers: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()


def _final_duplicate_check(editor_ref):
    editor = editor_ref()
    if editor is None or not getattr(editor, "note", None):
        return
    try:
        result = editor.note.fields_check()
        editor._update_duplicate_display(result)
    except Exception:
        _logger.debug("final duplicate check skipped", exc_info=True)


def _schedule_recheck(editor):
    from aqt.qt import QTimer

    timer = _timers.get(editor)
    if timer is None:
        timer = QTimer()
        timer.setSingleShot(True)
        ref = weakref.ref(editor)
        timer.timeout.connect(lambda: _final_duplicate_check(ref))
        _timers[editor] = timer
    timer.start(_RECHECK_DELAY_MS)  # restarts the countdown (debounce)


def _schedule_for_note(note):
    for editor in list(_editors):
        if getattr(editor, "note", None) is note:
            _schedule_recheck(editor)


def on_editor_did_init(editor):
    _editors.add(editor)


def on_typing_timer(note):
    _schedule_for_note(note)


def on_unfocus_recheck(changed, note, current_field_idx):
    _schedule_for_note(note)
    return changed


def on_editor_did_load_note(editor):
    _sync_button_state(editor)
    _schedule_recheck(editor)


# ------------------------------------------------------------------ #
#  Registration                                                        #
# ------------------------------------------------------------------ #

def _prepare_fields(*args):
    from . import _get_macos_dict
    from .structured_lookup import INDEX_CACHE_SIZE, prepare
    config = _cfg()
    names = {
        connection["dict_name"]
        for model in config.get("note_types", {})
        for connection in connections_for(config, model)
        if connection.get("profile") == "structured" and connection.get("dict_name")
    }
    # Warming more sources than the index cache holds would evict the first ones.
    for name in sorted(names)[:INDEX_CACHE_SIZE]:
        try:
            prepare(_get_macos_dict(), name)
        except Exception:
            _logger.warning("Could not prepare dictionary %s", name, exc_info=True)


def register_hooks():
    gui_hooks.profile_did_open.append(_prepare_fields)
    gui_hooks.editor_did_init.append(on_editor_did_init)
    gui_hooks.editor_did_unfocus_field.append(on_editor_did_unfocus_field)
    gui_hooks.editor_did_unfocus_field.append(on_unfocus_recheck)
    gui_hooks.editor_did_fire_typing_timer.append(on_typing_timer)
    gui_hooks.editor_did_init_buttons.append(on_editor_did_init_buttons)
    gui_hooks.editor_did_load_note.append(on_editor_did_load_note)
