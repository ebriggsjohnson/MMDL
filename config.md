# Settings

Use **MMDL → Settings** to configure dictionaries and connections.

- `auto_generate` controls automatic fill for all note types. The editor’s book button changes this same setting. A crossed-out book means paused. **Fill Deck** works either way.
- `overwrite_existing`: allow automatic fill to replace text.
- `dictionaries`: which dictionary sources are enabled.
- `last_note_type` stores the note type ID selected when Settings was saved.
- `note_types`: connections for each note type, including the format and parts for each answer.

Example:

```json
{
  "note_types": {
    "Vocabulary": {
      "connections": [{
        "dict_name": "现代汉语规范词典",
        "profile": "xiandai_hanyu_sample",
        "input_field": "Word",
        "output_field": "Definition",
        "parts": ["pos", "definitions", "examples"]
      }]
    }
  }
}
```

Use `whole_entry` for plain complete text or `formatted` with `parts` set to `["definitions"]` for a styled, expandable answer. Use `compact` with the same parts to fold the answer earlier. Curated presets are defined in the code.
Missing fields and disabled dictionaries are skipped. No connection means
no automatic fill. Guided setup suggests common field names for review before saving.
The optional `noad_respelling` format uses `["pronunciation"]` with New Oxford American Dictionary.
An uncertain result leaves the answer untouched.


**Dictionary fields (experimental)** is a connection-only format. Use Settings to select fields and direction. The connection stores `profile` as `structured`, a list of `parts`, and a required `direction` for bilingual dictionaries. Changing the selected dictionary can change the available fields. Each destination field should have its own connection.

The Chinese preset supports `variants`, `register` and `cross_reference` alongside `pinyin`, `pos`, `definitions`, `examples` and `usage_notes`. Existing connections retain their selections. Recognized header metadata and alternate reading links are now separate from the main definition. Check the additional parts to keep them in a combined answer.
