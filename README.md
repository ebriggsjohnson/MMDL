# MMDL

Type a word, press **Tab**, and MMDL fills another Anki field using a dictionary on your Mac. Once you’ve downloaded a dictionary, lookups work offline.

![A Basic note with vélo on the front and a sample definition on the back](docs/walkthrough/editor.png)

[Make your first card with MMDL — walkthrough with screenshots](WALKTHROUGH.md)

[How it works, what ships and how to test a release](RELEASE.md)

## Install

MMDL requires Anki Desktop on macOS. The minimum Anki version is **26.09.4**. That’s the version tested on an Apple Silicon Mac running macOS 27.0.1.

If you have the MMDL code from [AnkiWeb](https://ankiweb.net/shared/addons), choose **Tools → Add-ons → Get Add-ons**, enter the code and restart Anki. If the listing is unavailable, you can build the add-on locally.

### Building locally

Download the [source archive](https://github.com/ebriggsjohnson/MMDL/archive/refs/heads/main.zip) and unzip it, or clone this repository. From the project folder, run this with Python 3.9 or newer.

```sh
python3 build_package.py
```

Install `dist/mmdl.ankiaddon` through **Tools → Add-ons → Install from file**,
then restart Anki. The build needs no downloads or third-party Python packages.

## Use

1. Download your dictionaries in Dictionary.app Settings.
2. Open **MMDL → Settings** and choose your note type. Automatic fill applies to that note type in every deck.
3. Choose **Add Connection…**. Pick your language and, if offered, the language for definitions.
4. Check the word field, answer field and sample. You can change the suggested dictionary or test another word. Click **Add Connection**, then **Save** in Settings.
5. Type a word and leave its field. The **典** button toggles automatic fill.

To change or undo setup, select the connection and use **Edit** or **Remove**.
To pick a dictionary without filtering by language, choose **Learning → Choose dictionary directly…**.
Give each connection its own answer field. If you choose a dictionary directly or edit a connection, MMDL asks before you reuse an answer field. When both connections run, the first successful lookup fills an empty field. With overwriting enabled, the last successful lookup wins.

Use **Manage Dictionaries…** to search by title or language and turn sources on or off. Click **Done**, then **Save**. Canceling Settings discards all pending edits. Apple Dictionary is omitted from MMDL’s lists.
Language pairs come from installed metadata. A dictionary may support only some words in one direction.

Existing text is kept unless you enable overwriting. **Fill Deck…** applies
your saved connections to existing notes in one undoable background operation.
Select a deck to include it and its subdecks. Filling the whole collection or
overwriting existing answers requires confirmation. All cards sharing an edited
note can display the change, including cards in other decks. Changing the word
does not automatically replace a nonempty answer with overwriting off.

### One readable answer

Choose **Format → Formatted entry** in a connection to put the complete macOS result in one field. Guided setup suggests this for dictionaries that otherwise use **Whole entry**.

The formatter highlights recognizable labels and breaks out numbered meanings and examples. Unfamiliar layouts may look plainer. For entries over 560 characters, the card puts the rest under **Show more** when it finds a safe break. The settings preview shows the expanded text. For a shorter opening, choose **Compact entry** in the same menu. It folds the answer before a recognized example when possible, or at a break in long text. **Show more** reveals everything after that point, including any later meanings. The compact preview shows the opening. All complete-entry formats use the article macOS returns, which can be in the other language for a shared spelling.

### Trying individual dictionary fields

Open **MMDL → Settings**. Add or edit a connection, pick the dictionary and select **Dictionary fields (experimental)** under **Format**. For a bilingual dictionary, confirm the lookup direction. Try a word in the preview and check the boxes for the parts you want. Click **Add Connection**, then **Save** in Settings.

- For Chinese translations in the Oxford English–Chinese or Crown Japanese–Chinese dictionary, choose **Translation readings** for the pinyin of meanings and **Example readings** for translated examples. Select the corresponding translation field too to see both together. The dictionary may supply only some readings. For a Chinese headword's own reading, use **Pronunciation**.
- For the Crown Japanese–Chinese dictionary, you can include English glosses when the entry provides them.
- Select several parts to combine them in one answer. For separate Anki fields, create a connection for each destination. For example, use the same word field for a Definitions connection and a Pronunciation connection.
- The menu shows field types observed in that dictionary version. Many entries only have some of them. Missing parts stay out of the answer. If nothing can be recovered, the add-on leaves the destination untouched.
- A dictionary may take a moment to prepare when first used. Preview retries automatically. If the editor displays a preparation message, leave the word field again when ready.
- This format reads local dictionary XML. It may choose a different entry from **Whole entry**, especially when both languages share a spelling. An arrow (→) identifies a linked entry whose definitions are shown. That entry may cover other senses or grammatical forms. A matching word can still have several meanings. Check the preview before bulk filling. Articles containing visible images are skipped.
- Existing connections keep their current format. To return to macOS text, choose **Whole entry**. This experimental format is available for the tested dictionary names and versions only.

### Default formats

- **现代汉语规范词典** supports pinyin, parts of speech, definitions, examples, usage notes, variant spellings, register and references. Lettered submeanings keep their own examples. To include recognized header variants, register labels or alternate reading links in an existing answer, check those parts in the connection. Its curated format converts input to simplified Chinese and retries the original spelling on a miss.
- For **New Oxford American Dictionary**, manual setup defaults to **Whole entry**. Select **Pronunciation only (respelling)** to fill a separate field with the dictionary’s respelling. This leaves the field untouched when the spelling or pronunciation cannot be matched confidently. For the complete text, use a separate whole-entry connection.
- For other dictionaries, manual setup defaults to **Whole entry** and guided setup suggests **Formatted entry**.

Set the format on each connection. Two connections can use the same dictionary and fill different fields.

## Development

Start with [the short code review guide](DESIGN.md#a-short-review-for-a-python-maintainer).
The field write rules fit in [fill.py](fill.py). Run `sh tests/release.sh --desktop`
for the [complete release checks](RELEASE.md#repeat-the-tests) on a configured Mac.

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m pytest
python3 cli.py --list-dicts
python3 cli.py --dict 现代汉语规范词典 --raw 学习
```

For optional dialog checks, install `PyQt6` and run `python3 tests/smoke_dialogs.py`.
They use fake note types and never open a collection.

See [DESIGN.md](DESIGN.md) for the code map and adding curated presets,
[THIRD_PARTY.md](THIRD_PARTY.md) for bundled dependencies, and
[RELEASE.md](RELEASE.md) for the AnkiWeb checklist and release tests.

Dictionary discovery uses private macOS APIs and may change between system
versions. Test installation, preview, automatic fill, bulk fill, and Undo in
a separate Anki base directory before publishing. Profiles within one base share their add-ons.
