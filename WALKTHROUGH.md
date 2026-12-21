# Your first card with MMDL

Say I’m making French flashcards. I type `vélo` on the front, hit **Tab**, and Anki fills in the back for me. I can leave the whole definition there or delete everything except “bike.”

![Anki’s Add window after pressing Tab. Front contains vélo and Back contains a definition and an example sentence.](docs/walkthrough/editor.png)

*I wrote the sample entry for these screenshots. Yours will look a little different.*

[Setup](#setup) · [Make a card](#make-a-card) · [Change the answer format](#change-the-answer-format) · [Fill an existing deck](#fill-an-existing-deck) · [Troubleshooting](#troubleshooting)

## Setup

You’ll need **Anki Desktop 26.09.4 or later on a Mac**. I tested this walkthrough with 26.09.4. Once you download a dictionary, lookups work offline.

### Get a dictionary

1. Hit **⌘ Space**, type `Dictionary`, and press Return.
2. Go to **Dictionary → Settings**. Check the dictionary you want and wait for it to download. I’m using the **Oxford-Hachette French Dictionary**.
3. Look up `vélo`. You should see something about a bicycle. For another language, try a word you already know.

### Install MMDL

If you already see **MMDL** in Anki’s menu bar, skip this part.

1. Search [AnkiWeb’s add-ons](https://ankiweb.net/shared/addons) for `MMDL`. Open the listing and copy the add-on code. If you can’t find the listing, follow the [local build and install instructions](RELEASE.md#building-locally), then skip to setup below.
2. In Anki, choose **Tools → Add-ons → Get Add-ons**, paste the code, and click **OK**.
3. Quit Anki completely with **⌘ Q** and reopen it. You should see **MMDL** in the menu bar.

### Tell MMDL where to put the definition

Open **MMDL → Settings…** and pick the **note type** you use when adding cards. For a new collection, **Basic** works fine.

> **Automatic fill goes by note type.** If you use Basic for French and organic chemistry, MMDL will try to look up your organic chemistry terms in the French dictionary, too. I’d [make a separate note type](https://docs.ankiweb.net/manual/editing#adding-a-note-type) under **Tools → Manage Note Types → Add**, base it on Basic, and call it **French**. Then pick **French** in MMDL Settings.

Click **Add Connection…**. A connection tells MMDL which field to read, which dictionary to use, and where to put the answer.

![Add Connection with French selected under Learning, English under Definitions in, Front and Back as the fields, and a preview of vélo.](docs/walkthrough/connection.png)

1. Set **Learning** to **French** and **Definitions in** to **English**. Check which dictionary comes up.
2. Set **Word field** to **Front** and **Answer field** to **Back**. If your fields are called **Word** and **Meaning**, use those instead.
3. Pick **Formatted entry**. Type `vélo` in **Preview** and hit Return. Try as many words as you like here. Preview doesn’t create cards.
4. Click **Add Connection**. Back in Settings, you should see **Front → Back**.

![Settings showing the new Front to Back connection, automatic fill checked, and overwrite unchecked.](docs/walkthrough/save.png)

Leave **Automatically fill definitions** checked and **Overwrite existing text** unchecked. Click **Save**. It’s easy to miss that last click.

## Make a card

Click **Add** in Anki. Check that **Type** matches the note type you just set up. With **Back** empty, type `vélo` in **Front** and hit **Tab**. Clicking out of Front works too.

Your answer should look something like the [first screenshot](#your-first-card-with-mmdl). Edit it if you like, then click **Add** to save.

**Try this before you make 500 cards.** On a fresh note, type `vélo` and hit Tab. Now go back, change `vélo` to `chien`, and hit Tab again. You’ll still have a bicycle on the back of your dog card.

MMDL leaves existing answers alone so you don’t lose your edits. To redo one answer, clear **Back**, click in **Front**, and hit **Tab** again. Now you should get “dog.”

### Pause automatic fill

Want to write a few answers yourself? Click the **book icon** on the editor toolbar. A slash through the book means automatic fill is paused. Click again to resume.

This changes **Automatically fill definitions** in Settings for **all note types** and stays that way after a restart. The book only appears on note types with a connection. You can still run **Fill Deck…** while paused.

## Change the answer format

Go to **MMDL → Settings…**, select the connection, and click **Edit…**. Try `temps` in **Preview**. It’s a short word with a very long entry.

| If you want… | Try… |
| --- | --- |
| The full entry with the meanings broken up where possible | **Formatted entry**. Long answers can have a **Show more** link on the card, even if you see everything in Preview. |
| Less to read up front | **Compact entry**. It tries to tuck examples and later meanings under **Show more**. |
| The text as macOS returns it | **Whole entry**. This is a good way to check what the dictionary actually gave you. |
| Just a definition, pronunciation, or another specific part | **Dictionary fields (experimental)**, if available for your dictionary. Check the lookup direction and try a few words. |

Say your Chinese notes have three fields called **Hanzi**, **Pinyin**, and **Meaning**. If your dictionary offers both parts, make two connections.

- **Hanzi → Pinyin** for pronunciation
- **Hanzi → Meaning** for definitions

If you check both parts in one connection, they’ll both go into the same field.

When you’re done editing, click **Done**, then **Save** in Settings. Changing the format or removing a connection won’t change answers you’ve already saved.

### Dictionary-specific options

- **现代汉语规范词典** lets you select pinyin, definitions, examples and usage notes separately. Its preset tries simplified Chinese first, then the original spelling if needed.
- **Oxford English–Chinese and Crown Japanese–Chinese** offer **Translation readings** and **Example readings** for Chinese translations in **Dictionary fields (experimental)**. Select the translated text too if you want both. For a Chinese headword, use **Pronunciation**. Crown also offers English glosses where available.
- **New Oxford American Dictionary** offers **Pronunciation only (respelling)**. If MMDL can’t match the pronunciation confidently, it leaves the field alone.

Available fields depend on the dictionary version and entry. A linked entry (→) can cover a different meaning. Check a few examples in Preview before filling a deck.

## Fill an existing deck

Already have a list of French words with half the backs blank? You can fill them in one go.

1. Check the preview for a few of those words first. Save your settings.
2. Open **MMDL → Fill Deck…** and pick a small deck. I’d start with **French::Week 1** before doing all of **French**. Selecting a parent deck includes its subdecks.
3. Leave **Overwrite existing text** unchecked. This checkbox is separate from the one in Settings.

![Fill Deck with French week 1 selected and Overwrite existing text unchecked.](docs/walkthrough/fill.png)

Click **Fill**. Once it finishes, check a few notes in **Browse**. If something looks off, use **Edit → Undo** right away. One Undo reverses the whole fill.

If you have a French-to-English card and an English-to-French card made from the same note, changing the definition affects both, even if they’re in different decks.

## Troubleshooting

**My dictionary isn’t listed.** Check **MMDL → Show Available Dictionaries**. If it’s missing there, check the download in Dictionary. If it’s listed, open **Settings → Manage Dictionaries…**, check it, click **Done**, then **Save**. You can also pick **Choose dictionary directly…** under **Learning** when adding a connection.

**Preview works, but Tab does nothing.** Check the note type in the Add window. If the book is crossed out, click it to resume. If it’s missing, check that the note type has a saved connection. Make sure the answer field is empty. Even an image counts as content. Try a fresh note with the same word you used in Preview.

**It’s giving me the wrong language.** I tried German `bin` and got the English noun. A bilingual dictionary can have two entries spelled exactly the same way. If **Dictionary fields (experimental)** is available, try choosing the direction there.

**It says it’s preparing the dictionary.** Give it a moment. Preview retries on its own. In the editor, click back into the word field and hit Tab again.

**The definition is in Browse but I can’t see it when I study.** Check **Cards…** for that note type. Your [back template](https://docs.ankiweb.net/manual/templates/intro) needs to include the field you filled. For a field named **Meaning**, that’s `{{Meaning}}`.

**Can I study these on my phone?** The answer is saved in the note and goes along when you sync. New lookups need the Mac. If you use **Show more**, try one long card on your phone first. I haven’t verified that part on mobile yet.

Still stuck? Send me your macOS and Anki versions, the dictionary name, the word you tried, and what you expected to see. A screenshot of the preview helps. I don’t need your collection.
