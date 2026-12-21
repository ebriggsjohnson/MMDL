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
| Typing and the 典 switch | [editor.py](editor.py) | Checks the note type and which field you left. |
| Changing an answer | [fill.py](fill.py) | Both the editor and Fill Deck check the destination and overwrite setting here. A miss leaves the note alone. |
| Word lookup | [lookup.py](lookup.py), [dict_lookup.py](dict_lookup.py), [dictionary_metadata.py](dictionary_metadata.py) | Strips field markup, selects the saved source and calls macOS DictionaryServices. Private macOS interfaces make OS upgrades a compatibility risk. |
| What goes into an answer | [packs.py](packs.py), [profiles.py](profiles.py), [formatter.py](formatter.py) | Chooses complete text or selected parts. [formatted_entry.py](formatted_entry.py) styles and folds text. [entry_parser.py](entry_parser.py) handles specialist formats such as Chinese parts and English respelling. |
| Chinese conversion | [convert.py](convert.py), [vendor/opencc](vendor/opencc) | Converts between scripts locally when requested by a preset. |
| Experimental fields | [structured_lookup.py](structured_lookup.py), [structured.py](structured.py) | Builds an in-memory index from installed XML, then selects and renders fields. `dictionary_sources.py` checks versions and directions. `dictionary_body.py` reads records. `dictionary_keys.py`, `dictionary_senses.py` and `dictionary_thai.py` handle alternate names, sense links and special cases. See [DESIGN.md](DESIGN.md). |
| What ships | [build_package.py](build_package.py), [manifest.json](manifest.json) | Builds a ZIP with an explicit file list, metadata, settings, code and license notices. |
| What stays here | [tests/](tests/), [tools/](tools/README.md), [cli.py](cli.py) | Tests, corpus analysis, experiments and command-line lookup stay outside the add-on. Local captures and reports belong in ignored datasets/. |

## Before uploading

1. **Make the source reproducible.** Review `git status --short` and ensure every file in the build list is versioned when you make the release commit. Include the tests and necessary development tools. Run the checks again from that clean checkout. Keep personal meta.json, caches, datasets and dist out of Git.
2. **Check compatibility.** The release minimum is Anki 26.09.4 (`260904`). Desktop checks ran on one Apple Silicon Mac with macOS 27.0.1, PyQt 6.11.0 and runtime Qt 6.11.2. Keep the supported range separate from untested hardware and macOS versions. The earlier isolated Python checks on 2.1.50 did not cover its original app bundle.
3. **Try a new setup.** Use the disposable base in the desktop checks. Verify settings, preview, Tab-to-fill, the duplicate warning, a long answer, subdeck scope and Undo. Check a missing word and an existing answer.
4. **Check the claims.** For bilingual words, manually verify language and meaning. On the test Mac, ordinary macOS lookup returned English articles for German *bin*, Italian *dire* and Spanish *soy*. In experimental Dictionary fields, German and Spanish followed cross-references and Italian was ambiguous. Eighteen long answers expanded and collapsed without horizontal overflow in desktop WebEngine at 320, 375 and 430 CSS pixels. Verify a synced long card on the intended phone before claiming mobile support. Offer Whole entry if folding is unsuitable. Lookup requires Anki Desktop on macOS.
5. **Upload only the tested file** `dist/mmdl.ankiaddon`. Use the [official packaging guide](https://docs.ankiweb.net/addons/sharing) and check the [current terms](https://ankiweb.net/account/terms) and upload form. Keep the MIT and OpenCC notices. Include a support contact and a description of what was tested. The archive contains no Apple dictionary articles or indexes. Review rights separately before sharing decks containing copied definitions.

**Development installation warning** — If your own addons21/mmdl points at this checkout, use a separate Anki base directory for install tests. A new profile within the same base shares the add-on folder. Avoid installing over the development link or loading a second copy under a numeric ID.

## Repeat the tests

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

**MMDL — macOS Multilingual Dictionary Lookup**

**Tags** `dictionary macos vocabulary languages offline`

**Support page** [GitHub Issues](https://github.com/ebriggsjohnson/MMDL/issues)

### Description

Type a word on the front of a card, hit **Tab**, and MMDL fills in the back from a dictionary on your Mac. Keep the whole entry or edit it down to the one meaning you’re studying.

**Requires Anki Desktop on macOS.** Once you’ve downloaded a dictionary, lookups work offline. No API key needed.

1. Open the **Dictionary** app on your Mac. In **Dictionary → Settings**, check the dictionary you want and let it download.
2. In Anki, go to **MMDL → Settings…** and choose your note type. Automatic fill applies to that note type in every deck.
3. Click **Add Connection…**, pick a dictionary, and choose the word and answer fields. With **Basic**, try **Front → Back**.
4. Start with **Formatted entry**. Preview a word you know, click **Add Connection**, then **Save**.
5. Open **Add**, type a word in Front and hit Tab. Click **典** in the editor to pause or resume automatic fill.

[Connection settings](https://github.com/ebriggsjohnson/MMDL/blob/8730152c6fb0192e16af763f1bb27050a3e602ca/docs/walkthrough/connection.png) · [Example card](https://github.com/ebriggsjohnson/MMDL/blob/8730152c6fb0192e16af763f1bb27050a3e602ca/docs/walkthrough/editor.png)

**Already have a deck of words?** Try **MMDL → Fill Deck…** on a small deck first. It includes subdecks. Leave overwrite off to protect existing answers. One Undo immediately after the fill reverses the batch. Cards made from the same note share its fields.

**A few things worth knowing**

- Changing a word won’t replace an existing answer by default. To redo just one, clear the answer and Tab out of the word field again.
- Bilingual dictionaries sometimes return the other language for a shared spelling. Check the preview. **Dictionary fields** is experimental and available for selected dictionary versions.
- Definitions are saved in your notes and go along when you sync or export. New lookups require your Mac. No macOS dictionary articles are bundled.
- Tested with Anki 26.09.4 on an Apple Silicon Mac running macOS 27.0.1. Dictionary availability and lookup behavior may vary after macOS updates.

[Report a problem](https://github.com/ebriggsjohnson/MMDL/issues) with your Anki and macOS versions, dictionary, and example word. Please leave out your collection and private notes.

[Source code](https://github.com/ebriggsjohnson/MMDL) · MIT license · Includes OpenCC under Apache 2.0
