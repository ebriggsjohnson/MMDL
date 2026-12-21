# Code map

Start with the [plain-language project tour](RELEASE.md) for the user workflow.

## A short review for a Python maintainer

Read these functions in order. They cover how one word gets from a note into a saved answer.

1. [fill.py](fill.py) is the place to review first. `fill_connection` contains the field assignment. It rejects missing fields, the same input and output, protected content, empty queries, misses and unchanged answers. You can test the rule with a plain Python dictionary in place of an Anki note.
2. [lookup.py](lookup.py) supplies the answer. `run_connection` checks the selected dictionary and chooses a profile. `lookup_macos` handles the usual text path. The return value is either an HTML string or an empty string to skip the write.
3. [editor.py](editor.py) decides when to call the first two functions. Look at `on_editor_did_unfocus_field`. It handles only connections starting at the field the user just left. Returning True asks Anki to refresh the editor. A previous add-on may already have requested a refresh.
4. [gui.py](gui.py) applies the same rule in `FillDeckDialog._do_fill`. The worker collects changed notes before the single call to `update_notes`. If a lookup raises an unexpected error, the batch stops before that call. In the editor a failure is logged and the remaining connections still run.
5. [tests/test_routing.py](tests/test_routing.py) shows examples with synthetic notes. [tests/smoke_anki.py](tests/smoke_anki.py) verifies the packaged code against Anki's collection and Undo.

A useful check is to search for `note[target] =` and `update_notes(` in the shipped modules. The first changes a field in memory. The second persists the bulk operation. The editor lets Anki handle its usual save.

```text
Editor field loses focus ─┐
                          ├─ fill_connection → run_connection → answer HTML
Fill Deck worker ─────────┘         │
                                    └─ assign only when the answer changes

Connection preview → lookup and display only
```

## Maintenance risks

- **Multiple connections to one destination.** Guided setup blocks a second connection to an occupied field. Direct setup and editing ask before creating a new overlap. Existing overlaps are preserved. With overwriting off the first successful answer normally wins. With overwriting on later connections can replace it. Bulk fill also reads fields in connection order, so a generated answer can become another connection's input. Use a separate destination for each connection unless this behavior is intentional.
- **Private interfaces.** The duplicate indicator workaround in [editor.py](editor.py) calls Anki's private `_update_duplicate_display` after a timer. Verify the duplicate border and responsiveness after Anki upgrades. Dictionary discovery in [dict_lookup.py](dict_lookup.py) relies on private macOS functions. Test with downloaded and missing dictionaries after OS upgrades.
- **Large collections.** Deck selection finds note IDs on the UI thread. The background worker holds changed notes until the final save. This keeps Undo simple but memory use grows with the number and size of answers. Measure a large disposable deck before changing the save strategy.
- **Experimental extraction.** [structured.py](structured.py) walks nested XML with state inherited from the surrounding entry. Before changing it, add a tiny synthetic case showing the enclosing meaning, example and translation. Compare the exact output, including hidden text and punctuation, with the prior build. A successful lookup alone tells you little about field boundaries.

## File responsibilities

- `__init__.py` registers menus and editor hooks.
- `editor.py` selects the connections triggered by the editor and controls the toolbar toggle.
- `fill.py` checks write permissions and applies one connection to a note.
- `lookup.py` selects a dictionary and applies its query conversion and preset.
- `dict_lookup.py` calls macOS DictionaryServices through ctypes.
- `dictionary_metadata.py` checks for downloaded entry data and reads languages.
- `packs.py` matches exact dictionary names to curated presets and defaults.
- `profiles.py` defines the supported parsing recipes and output parts.
- `entry_parser.py` extracts structured parts from dictionary text.
- `formatter.py` escapes text and renders the selected parts as HTML.
- `gui.py` contains Settings, Manage Dictionaries and Fill Deck.
- `connection_dialog.py` handles guided setup, field choices and preview.
- `widgets.py` contains the shared Qt layouts and native list drawing.
- `convert.py` lazily loads the bundled Chinese script converters.
- `build_package.py` includes only runtime files in the installable archive.

The parser and formatter have no Anki UI dependencies. Bulk fill performs its
lookups on a worker and calls Anki's `update_notes()` once for a single undo step.
The field-unfocus hook preserves earlier add-ons' `changed` value.

## Add a curated preset

1. Capture short raw entries with `cli.py --dict "Dictionary name" --raw word`.
2. Record the source dictionary version and include difficult cases.
3. Add a recipe in `profiles.py` and a matching entry in `packs.py`.
4. Add synthetic samples and expected results under `tests/fixtures/`, then test them.

Presets target specific dictionaries, not languages. Unknown dictionaries
retain their complete text. Unsupported preset IDs fall back to whole entry.
Keep regression fixtures synthetic. Store local source comparisons under ignored datasets/.

## Settings

`dictionaries[name]` contains the use switch and default format for new routes.
`note_types[name].connections` contains explicit input-to-output routes. No
connection means no automatic fill. Input and output fields must be different.

Settings are edited in a copy until Save. Switching note types first saves the
current edits into that copy. Cancel discards them.

## Tests

`python3 -m pytest` tests the parser, metadata, routing, HTML, and a freshly
built package. The package test imports the extracted add-on in an isolated
Python process, so missing runtime files cannot be masked by this checkout.
All tests belong to this repository; no companion project is required.

See [the parser development toolkit](tools/README.md) for local XML sampling, annotation, and benchmark comparisons.

## XML field mapping observations

Use the structure of the individual entry before assuming a format from the bundle. The same bilingual source may contain both layouts. Class names below refer to tokens in a whitespace-separated class attribute.

- In 现代汉语规范词典, start with the visible sg group. se2 may contain a sense number (sn), a part of speech (pos), and a register (reg). Inside msDict, df includes all definition sentences. Each ex in eg is a separate example. Keep inline text inside rf. Skip hidden subEntryBlock placeholders. A rare entry for 泵 has etym between hg and sg. The live lookup includes that origin, so preserve it separately.
- In New Oxford American Dictionary, se1 can carry a shared part of speech. msDict can occur directly or inside numbered groups. The pronunciation group may hold both a respelling and IPA. Keep them distinct. An empty title with an XHTML reference article is not a lookup headword.
- In 牛津英汉汉英词典, hwg contains the headword and variants. gramb contains ps and one or more semb groups. A direct trg holds a translation. A trg under exg belongs with the example ex. A trans element with ty_pinyin is a reading. Treating every trans as a new translation would mix all three fields. The 3D entry was checked against live text.
- In German–English, tgr can contain gender next to a translation. In Duden, the headword can contain syllable markup. Preserve text nested inside spans.
- A synList may supplement an idiom or a regular definition. Its presence alone does not identify a thesaurus.

Family counts are triage aids only. Check rare layouts and visible text before enabling any new preset. Do not assume XML title uniqueness or that a successful XML parse means all learner-facing content has been extracted.

Checked one msDict and one gramb example in each mixed bundle (Bengali, Hindi, Marathi, Odia, Punjabi, Sanskrit, Telugu, Urdu and Oxford Cantonese paired with English). The first layout used hg and sg. The other used hwg and sometimes nested gramb under encl. In all nine comparisons the root lang was absent or identical between layouts. Choose the parser from entry structure, then verify translation direction separately.

## Guided setup and English pronunciation

Language suggestions use the language names in the installed metadata. Flags provide optional visual cues. Suggested fields are editable and the route is staged until Settings is saved. Source and target language choices filter the dictionary list. They cannot force DictionaryServices to choose a particular translation direction. Preview, automatic fill and deck operations use the selected dictionary.

The New Oxford American Dictionary 2.6 manual default remains whole entry. Its optional pronunciation profile extracts one respelling only when the header repeats the requested word, optionally with matching syllabification. Ambiguous groups or a different headword produce an empty result so the caller skips the write. The add-on ships without XML indexes or development tools.


## Experimental dictionary fields

The optional connection format has a separate path through structured_lookup.py and structured.py. A versioned allowlist in dictionary_sources.py specifies recognized dictionary names, bundle IDs and supported directions. The field menu is based on observed XML tags. Existing presets and the CLI text parser are separate.

The shared reader in dictionary_body.py streams the installed, length-prefixed records. A single worker builds a title-to-offset map in memory. A four-entry LRU bounds the number of cached dictionary indexes. Profile opening prepares the first four configured sources. Each lookup rechecks the file identity. Only the matched blocks are read again. The editor never waits for a cold build. The preview polls a pending build and bulk fill can wait on its own worker. A stale or unknown source must never silently substitute another dictionary.

For bilingual records the chosen direction filters candidates first. A unique exact title can override the plain-text answer. Alternate spellings are restricted to supported layouts in dictionary_keys.py. Multiple matches or a heading inferred from returned text require one complete visible-text match, ignoring whitespace and canonical Unicode differences. An explicit definition link can supply a meaning from one same-dictionary, same-direction target verified by ID and title. Linked definitions display the target title after an arrow. This is important when a reference points to a related expression rather than a base form. There is no recursive chain or guessing from a translation. POS and readings remain those of the originally requested article.

The extractor records text and tails in source order. Ownership is local to a tagged field, a sense scope, and an optional example group. Separate example translations and translation readings stay out of definitions. Unknown words remain in Other text. That field may include labels, numbering and separators. It is diagnostic and cannot reconstruct the printed entry. Markup is escaped at rendering. Only checked fields are rendered. The parser does not create Anki fields or alter templates. XML support remains experimental because field boundaries, language direction and the learner's intended meaning cannot be validated from structural counts alone.

The experimental resolver keeps example, phrase and note links out of definition redirects. It deduplicates identical full links, including the sense fragment, and preserves ambiguous references as selectable text. Scoped Tamil, Telugu and Urdu links require a single visible sense ID within the verified record. dictionary_senses.py recognizes a literal pointer format and never evaluates expressions. dictionary_thai.py projects an explicit derivative or variant only after the complete parent matches the live result. Thai generic displayed-heading matches still require review when spellings differ.

A translation group can contain more than one Chinese translation, and a written translation can have several readings. The structured extractor tracks the most recent direct translation within each group. Readings use that identifier and the example and sense scope. Missing or hidden targets start a new line. Earlier connections with `reading` still select both `definition_reading` and `example_reading`. The Korean–English resolver can project a named derivative directly under the derivative block or within a sense after a complete visible parent match.

The Chinese XML comparison tests consistency between two extractions from one source. It cannot establish which homograph or inflection the learner intended. Keep these questions separate in evaluation. A future learned ranker would need context and independently labeled choices between candidate entries.

### Compact export and context experiments

For Chinese learners, minimize the amount of reading per card by keeping one chosen meaning group, at most two translations and one short bilingual example pair from the same group. The prototype is local and separate from the add-on. The first option follows source order. Multiple choices require individual review. A single displayed option is only a coverage observation. In particular, entries can be missing. Avoid using pinyin alone to identify the sense.

When comparing new methods, check candidate availability first, then title choice, then sense, then exported fields. Test each selected field in isolation as well as combined. Keep abstentions visible. Evaluate whether the proposed choice helps someone studying the word in context. A system that copies every XML tag correctly can still supply the wrong article. The development-only context ranker is not shipped.

## Formatting complete entries

Guided setup suggests formatted when the pack uses whole_entry and no dictionary profile is saved. The standard lookup supplies one text result. formatted_entry.py escapes slices of that text in order and applies inline styling to recognizable markers. No XML, direction inference or part extraction is required. Native details folds long answers near a structural break, sentence or space. Unbroken strings stay visible. A successful round trip verifies preservation of the returned text only. Sense choice and visual quality need separate review.
