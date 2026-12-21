# MMDL release guide

Lead with Formatted entry. Keep Dictionary fields labeled experimental. Mention that macOS can choose the other language for a shared spelling.

## How it works in one minute

Imagine a Basic note with a French word on the front. In Settings you save a connection from **Front** to **Back** using the French–English dictionary. When you type *temps* and press Tab, Anki tells MMDL you left Front. MMDL reads that field, asks the selected dictionary for its article and writes formatted HTML into Back. Long answers can expand with **Show more**. Anki saves the note and uses your existing card template to show it.

Three consequences matter when explaining it to users.

- **Answers are snapshots.** Reviewing the card does not run a lookup. Removing a connection or uninstalling MMDL leaves saved answers in place. Changing Front later can leave a stale answer because the default protects existing text. Clear the old answer and leave Front again to refresh it.
- **The note is the unit of editing.** All cards made from that note can show the changed field, even if a sibling card is in a different deck. Fill Deck includes subdecks. Its overwrite switch is separate from automatic fill. Undo immediately reverses the bulk operation.
- **Lookup is local.** MMDL has no server, analytics or API key. Dictionary downloads happen through macOS. Answers become ordinary note content and can travel with Anki sync or exports. Connections live in Anki's local add-on settings, keyed by note type and field names. Check mappings after renaming fields or switching profiles that use the same names.

## Where to look in the code

For a short review of the code that can change a note, follow the [five-step reading guide](DESIGN.md#a-short-review-for-a-python-maintainer).

| If you want to understand… | Start here | What happens |
|---|---|---|
| Startup and menus | [__init__.py](__init__.py) | Registers handlers with Anki and opens the local dictionary service on demand. |
| Settings and bulk changes | [gui.py](gui.py), [config.json](config.json), [config.md](config.md) | Stages changes until Save. Bulk fill uses a separate worker and saves changed notes together for Undo. |
| Adding and editing connections | [connection_dialog.py](connection_dialog.py), [widgets.py](widgets.py) | Maps fields, previews a lookup and draws the reusable controls. |
| Typing and the book button | [editor.py](editor.py) | Checks the note type and which field you left. |
| Changing an answer | [fill.py](fill.py) | Both the editor and Fill Deck check the destination and overwrite setting here. A miss leaves the note alone. |
| Word lookup | [lookup.py](lookup.py), [dict_lookup.py](dict_lookup.py), [dictionary_metadata.py](dictionary_metadata.py) | Strips field markup, selects the saved source and calls macOS DictionaryServices. Private macOS interfaces make OS upgrades a compatibility risk. |
| What goes into an answer | [packs.py](packs.py), [profiles.py](profiles.py), [formatter.py](formatter.py) | Chooses complete text or selected parts. [formatted_entry.py](formatted_entry.py) styles and folds text. [entry_parser.py](entry_parser.py) handles specialist formats such as Chinese parts and English respelling. |
| Chinese conversion | [convert.py](convert.py), [vendor/opencc](vendor/opencc) | Converts between scripts locally when requested by a preset. |
| Experimental fields | [structured_lookup.py](structured_lookup.py), [structured.py](structured.py) | Builds an in-memory index from installed XML, then selects and renders fields. `dictionary_sources.py` checks versions and directions. `dictionary_body.py` reads records. `dictionary_keys.py`, `dictionary_senses.py` and `dictionary_thai.py` handle alternate names, sense links and special cases. See [DESIGN.md](DESIGN.md). |
| What ships | [build_package.py](build_package.py), [manifest.json](manifest.json) | Builds a ZIP with an explicit file list, metadata, settings, code and license notices. |
| What stays here | [tests/](tests/), [tools/](tools/README.md), [cli.py](cli.py) | Tests, corpus analysis, experiments and command-line lookup stay outside the add-on. Local captures and reports belong in ignored datasets/. |

## Building locally

Download and unzip the [source archive](https://github.com/ebriggsjohnson/MMDL/archive/refs/heads/main.zip) or clone this repository. In the project folder, run the following with Python 3.9 or later. The build uses only the standard library.

```sh
python3 build_package.py
```

In Anki, choose **Tools → Add-ons → Install from file**, select `dist/mmdl.ankiaddon` and restart Anki. If MMDL is already installed through AnkiWeb, avoid installing a second copy.

## Before uploading

1. **Make the source reproducible.** Review `git status --short` and ensure every file in the build list is versioned when you make the release commit. Include the tests and necessary development tools. Run the checks again from that clean checkout. Keep personal meta.json, caches, datasets and dist out of Git.
2. **Check compatibility.** The release minimum is Anki 26.09.4 (`260904`). Desktop checks ran on one Apple Silicon Mac with macOS 27.0.1, PyQt 6.11.0 and runtime Qt 6.11.2. Keep the supported range separate from untested hardware and macOS versions. The earlier isolated Python checks on 2.1.50 did not cover its original app bundle.
3. **Try a new setup.** Use the disposable base in the desktop checks. Verify settings, preview, Tab-to-fill, the duplicate warning, a long answer, subdeck scope and Undo. Check a missing word and an existing answer.
4. **Check the claims.** For bilingual words, manually verify language and meaning. On the test Mac, ordinary macOS lookup returned English articles for German *bin*, Italian *dire* and Spanish *soy*. In experimental Dictionary fields, German and Spanish followed cross-references and Italian was ambiguous. Eighteen long answers expanded and collapsed without horizontal overflow in desktop WebEngine at 320, 375 and 430 CSS pixels. Verify a synced long card on the intended phone before claiming mobile support. Offer Whole entry if folding is unsuitable. Lookup requires Anki Desktop on macOS.
5. **Verify the exact file.** Run `shasum -a 256` on the archive you plan to select and compare the result with the passing test log. A different checkout’s `dist/mmdl.ankiaddon` can have the same name and different contents. Use `python3 -m zipfile -l` with that same path to check for a root `__init__.py`, no enclosing folder and no `__pycache__` directories. See [Sharing Add-ons](https://docs.ankiweb.net/addons/sharing).
6. **Review the listing and licenses.** [AnkiWeb’s terms](https://ankiweb.net/account/terms) require AGPLv3 or a compatible license. State the MIT license, retain the OpenCC license and notice, and keep macOS dictionary articles and indexes out of the archive. Use original sample text in screenshots. Include a support contact and the tested versions.

**Development installation warning** — If your own addons21/mmdl points at this checkout, use a separate Anki base directory for install tests. A new profile within the same base shares the add-on folder. Avoid installing over the development link or loading a second copy under a numeric ID.

## Checks after an Anki update

- [Hooks](https://docs.ankiweb.net/addons/hooks-and-filters) and [Qt](https://docs.ankiweb.net/addons/qt). Verify the menu, book button (pause, resume and visibility), Tab and duplicate warning. The last check calls a private Anki method in `editor.py` that could change.
- [Background operations](https://docs.ankiweb.net/addons/background-ops). Time deck selection separately from the fill. MMDL finds note IDs on the UI thread before confirmation. The lookups and single undoable write run in a background `CollectionOp`. If selection stalls, move the search into a `QueryOp`.
- [Add-on folders](https://docs.ankiweb.net/addons/addon-folders) and [configuration](https://docs.ankiweb.net/addons/addon-config). Verify reinstall preserves settings under the same ID. A local install and an AnkiWeb install use different folders. Never package personal `meta.json`.

## Repeat the tests

For development, start with the [code map](DESIGN.md) and [field write rules](fill.py). In a development environment you can run the unit tests and try local lookups without starting Anki.

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q
python3 cli.py --list-dicts
python3 cli.py --dict 现代汉语规范词典 --raw 学习
```

On a Mac with the bundled Anki Python layout and the development requirements installed, run the following from the project root.

```sh
sh tests/release.sh --desktop
```

The command runs pytest, builds the archive, checks ZIP integrity, exercises Qt settings, installs and reinstalls under two folder names, tests synthetic editor and bulk cases in temporary collections, then starts a separate offscreen Anki instance. The final step requires a downloaded Oxford-Hachette French Dictionary. Omit `--desktop` to skip the live dictionary step. The script prints the archive SHA-256 so you can identify the exact file. It does not publish anything.

For a separate stress test with the current Anki app, run this after building the archive.

```sh
contents=/Applications/Anki.app/Contents
PYTHONPATH="$contents/Resources/app_packages" \
  "$contents/Frameworks/Python.framework/Versions/Current/bin/python3" \
  tests/smoke_bulk.py dist/mmdl.ankiaddon
```

This checks 25,000 notes plus one in an unrelated deck. It uses real Anki storage, a synthetic dictionary and a disposable collection. It checks 20,000 updates, 2,500 protected answers, 2,500 misses and one Undo. The timing excludes macOS dictionary lookup.

For optional tests using previously collected local inputs, see [tools/README.md](tools/README.md). Compare counts, missed queries, text preservation and saved card output separately. A returned article can be perfectly preserved and still answer the wrong question.

## Prepare the AnkiWeb listing

Use the [Share Add-on form](https://ankiweb.net/shared/upload). Use one branch with minimum and maximum set to the tested Anki version, currently `26.09.4`. Leave the maximum positive to allow newer versions. Choose the exact archive whose checksum was printed by the passing release checks. Keep its checksum with the source revision. After publication, verify the assigned code in a separate Anki base and add the direct listing link to the installation instructions.

## Suggested AnkiWeb listing

**Auto-Fill Definitions with macOS Dictionary (MMDL)**

**Tags** `dictionary macos autofill vocabulary translation chinese pinyin offline`

**Support page** [GitHub Issues](https://github.com/ebriggsjohnson/MMDL/issues)

### Description

**Turn your Mac’s dictionaries into Anki flashcards.**

Type a word in **Front** and press **Tab**. MMDL fills in **Back** with a definition or translation you can edit. Already have a vocabulary deck? Fill the empty answers in one batch.

Free and open source. Lookups work offline with dictionaries you download in Apple’s Dictionary app. No subscription or API key required.

![Example of a French card after pressing Tab in Anki](https://raw.githubusercontent.com/ebriggsjohnson/MMDL/main/docs/walkthrough/editor.png)

**Get started**

1. Download a dictionary in **Dictionary → Settings** on your Mac.
2. In Anki, open **MMDL → Settings…**, choose your note type and click **Add Connection…**.
3. Pick a dictionary. For **Basic**, set **Front → Back**. Preview a word, click **Add Connection**, then **Save**.
4. Open **Add**, select the same note type, type a word and press **Tab**.

![Setting up French to English with a sample preview](https://raw.githubusercontent.com/ebriggsjohnson/MMDL/main/docs/walkthrough/connection.png)

**Learning Chinese?** Fill separate fields for pinyin, definitions and examples when available. MMDL also works with Japanese, French, Spanish, German, Korean and other dictionaries. Options vary by dictionary. **Dictionary fields** is experimental.

**The book icon** appears on note types with a connection. Click it to pause or resume automatic fill for all note types. A slash means paused, even after restarting Anki.

**Fill an existing deck** with **MMDL → Fill Deck…**. It includes subdecks and works even while automatic fill is paused. Leave overwrite off to protect existing answers. One **Undo** right after filling reverses the batch.

**Before you fill a deck**

- Connections apply across decks by note type. Cards from the same note share the answer. Saved definitions sync with your notes.
- I’ve tested the Chinese dictionaries extensively. Use other dictionaries at your own risk. Check a few words first, especially when a spelling exists in both languages.
- Requires Anki Desktop 26.09.4 or later on macOS. Tested on Anki 26.09.4 with macOS 27.0.1 on Apple Silicon.
- I used AI to help write the code. Definitions come from your Mac’s dictionaries. The screenshots use sample text.

[Walkthrough](https://github.com/ebriggsjohnson/MMDL/blob/main/WALKTHROUGH.md) · [Report a problem](https://github.com/ebriggsjohnson/MMDL/issues) · [Source code](https://github.com/ebriggsjohnson/MMDL)

MIT license. Includes OpenCC under Apache 2.0. No macOS dictionaries are bundled.
