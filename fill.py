"""The rules for writing a note, shared by the editor and Fill Deck.

A connection maps one input field to one answer field. Callers choose which
connections to run and when to save. This module never saves a note itself.
"""

from .lookup import field_word, run_connection


def connections_for(config: dict, note_type: str) -> list:
    """A new or renamed note type has no implicit connections."""
    settings = config.get("note_types", {}).get(note_type, {})
    return settings.get("connections", [])


def fill_connection(note, connection: dict, backend, config: dict, *, overwrite: bool) -> bool:
    """Return True only if this connection actually changed an answer."""
    source = connection.get("input_field")
    target = connection.get("output_field")
    if not source or not target or source == target:
        return False
    if source not in note or target not in note:
        return False

    # Check the stored HTML. Even a field with no visible text may contain media.
    previous = note[target]
    if previous.strip() and not overwrite:
        return False

    word = field_word(note[source])
    if not word:
        return False

    answer = run_connection(connection, word, backend, config)
    # A miss must never clear an existing answer, even during an overwrite.
    if not answer or answer == previous:
        return False
    note[target] = answer
    return True
