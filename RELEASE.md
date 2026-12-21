# MMDL release guide

**Recommendation for the first release** — Run a small Mac beta before listing the add-on publicly. Lead with Formatted entry. Keep Dictionary fields labeled experimental. Make it clear that macOS may choose the other language for a shared spelling.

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
| What stays here | [tests/](tests/), [tools/](tools/README.md), [cli.py](cli.py), PLAN.md | Tests, corpus analysis, experiments, command-line lookup and work history stay outside the add-on. Local captures and reports belong in ignored datasets/. |

## Before uploading

1. **Make the source reproducible.** Review `git status --short` and ensure every file in the build list is versioned when you make the release commit. Include the tests and necessary development tools. Run the checks again from that clean checkout. Keep personal meta.json, caches, datasets and dist out of Git.
2. **Check compatibility.** The desktop checks passed on one Apple Silicon Mac running macOS 27.0.1 with Anki 26.09.4 and Qt 6.11.0. They also passed at the manifest minimum in an isolated Python environment with Anki and aqt 2.1.50 and Qt 6.2.4. The older test used Python packages with update prompts disabled. We have not tested the original 2.1.50 app bundle, Qt 5 or other macOS versions. Keep the listing specific about what was tested.
3. **Try a second Mac.** Have someone unfamiliar with MMDL start with a single downloaded dictionary. Observe whether they can save a connection and add a card without help. Try a miss, an existing answer, an ambiguous spelling, a long answer, Fill Deck and Undo. Ask for their Anki and macOS versions, dictionary name, word and expected versus actual result. Avoid requesting their collection.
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

## Publish a GitHub beta

The checkout already has an `origin` remote for [ebriggsjohnson/MMDL](https://github.com/ebriggsjohnson/MMDL). From the project root, check the branch and working files first. These commands assume you are on `main` and have no earlier staged changes.

```sh
git status --short --branch
git fetch origin
git rev-list --left-right --count main...origin/main
```

If the two counts are zero, the branches match. Otherwise review the differences before continuing. Create a branch and stage the files for this beta.

```sh
git switch -c release/mmdl-beta
git add -- .gitignore README.md DESIGN.md RELEASE.md WALKTHROUGH.md docs/walkthrough config.md ./*.py tests tools
git diff --cached --stat
git diff --cached --check
git status --short
```

Review the staged paths. Include the [walkthrough](WALKTHROUGH.md) and its four screenshots, all the new Python modules, tests and developer tools. Keep `meta.json`, `datasets/`, `dist/`, `.agents/`, `AGENTS.md` and `PLAN.md` out of the commit. Check that no unrelated files have appeared under `tests/` or `tools/`. Then run the release checks, commit and push the branch.

```sh
sh tests/release.sh --desktop
git commit -m "Prepare MMDL for a macOS beta"
git push -u origin release/mmdl-beta
```

1. [Open a pull request](https://github.com/ebriggsjohnson/MMDL/compare/main...release/mmdl-beta) into `main`. Review the file list and merge when ready.
2. From a clean checkout of the merged revision, repeat the release checks. If the source has changed, retest the new archive. Record the SHA-256 printed by the script.
3. [Draft a GitHub release](https://github.com/ebriggsjohnson/MMDL/releases/new) at the tested commit. Use an unused tag such as `v0.1.0-beta.1`, select **pre-release**, and attach only `dist/mmdl.ankiaddon`. Include the checksum, install steps, tested versions and known limitations. Tell testers to download that file from Assets. GitHub's automatic source archives are for developers.
4. Check repository visibility before sharing the link. A public pre-release is visible to everyone. For a private trial, keep access limited to invited testers. See [GitHub's release guide](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository).

## Suggested AnkiWeb description

**MMDL — Offline dictionary lookup for Anki on macOS**

Type a word, press Tab, and fill another field from a dictionary you downloaded in Apple's Dictionary app. Choose plain text, a formatted entry with expandable answers, or a compact opening. Selected dictionaries also offer individual fields such as pronunciation. Dictionary fields are experimental.

Open Dictionary on your Mac and download a dictionary in Settings. In Anki, choose **MMDL → Settings → Add Connection…**, check your note type and fields, preview a word and save. The **典** button pauses automatic fill. Existing answers are protected by default. Try **Fill Deck…** on a small deck first. It includes subdecks and supports Undo.

For Anki Desktop on macOS. Tested on Anki 26.09.4 and macOS 27.0.1. Dictionary availability varies. Bilingual lookups can return the other language, and some words have no result. Check the preview before filling many notes. Lookup runs locally. Saved answers are part of your Anki notes. No dictionary downloads are included.
