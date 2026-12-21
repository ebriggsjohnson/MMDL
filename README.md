# Auto-Fill Definitions with macOS Dictionary (MMDL)

Type a word in Anki and press **Tab**. MMDL fills in the definition from a dictionary on your Mac. Lookups work offline.

## User Guide

Requires Anki Desktop 26.09.4 or later on macOS.

1. Download a dictionary in **Dictionary → Settings** on your Mac.
2. In Anki, enter MMDL’s [AnkiWeb](https://ankiweb.net/shared/addons) code under **Tools → Add-ons → Get Add-ons** and restart. You can also [install from source](RELEASE.md#building-locally).
3. In **MMDL → Settings…**, select the **Basic** note type. Click **Add Connection…**, choose a dictionary and set **Front → Back**. Click **Add Connection**, then **Save**.
4. Click **Add**, select **Basic**, type a word in **Front** and press **Tab**. The definition appears in **Back**.

![Example French card with vélo on the front and a sample definition on the back](docs/walkthrough/editor.png)

## Details

- Connections apply across decks by note type. The [book icon](WALKTHROUGH.md#pause-automatic-fill) pauses or resumes automatic fill for all note types. A slash means paused.
- MMDL keeps existing answers by default. To refresh one, clear **Back** and press **Tab** from **Front**.
- **MMDL → Fill Deck…** fills existing notes in a deck and its subdecks, even when automatic fill is paused. **Edit → Undo** reverses the batch.
- For [Chinese vocabulary](WALKTHROUGH.md#change-the-answer-format), you can save pinyin and definitions in separate fields when available.

[Walkthrough with screenshots](WALKTHROUGH.md) · [Troubleshooting](WALKTHROUGH.md#troubleshooting) · [Report an issue](https://github.com/ebriggsjohnson/MMDL/issues)

## Disclaimers

- I’ve tested the Chinese dictionaries extensively. Use other dictionaries at your own risk. Check a few entries before filling a deck.
- I used AI to help write the code. The dictionaries supply the definitions.
- Tested on Anki 26.09.4 with macOS 27.0.1 on Apple Silicon.
- MMDL uses the [MIT License](LICENSE). OpenCC uses [Apache 2.0](THIRD_PARTY.md). No macOS dictionaries are bundled.
