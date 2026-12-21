# Developing dictionary presets

Run from the project root with Python 3.9+. The sampler needs macOS DictionaryServices and a downloaded dictionary. Evaluation and annotation work offline on saved captures.

```sh
python3 cli.py --list-dicts
python3 -m tools.sample --dict 现代汉语规范词典 --out datasets/run1 --count 1000
python3 -m tools.annotate datasets/run1/dev.json --out datasets/run1/evidence.json
python3 -m tools.evaluate datasets/run1/dev.json --report datasets/run1/before.json
# Change parser rules and rerun
python3 -m tools.evaluate datasets/run1/dev.json --baseline datasets/run1/before.json --report datasets/run1/after.json
python3 -m pytest -q
```

Use a fresh output path each time. The default seed is 42. Sampling selects unique titles without replacement, excluding homographs with duplicate titles. The 60/20/20 split is by title. Inspect development records, compare changes on validation, and score holdout only after freezing the parser. A new seed may overlap previous runs. Keep the source material and reports under the ignored datasets directory.

## What the tools measure

The reader in body.py supports the block and record layout observed on this Mac in SDCC 1.1 and NOAD 2.6. Apple can change that layout. It is confined to development. The sampler pairs XML with independent text lookups and retains misses. The annotation command extracts candidate readings, labels, definitions and examples from tagged spans. Hidden text and alternate pronunciations can appear in XML. Check grouping against the raw text.

The evaluator uses the preset associated with the captured dictionary unless given `--profile`. Only SDCC has automatic reference generation. It requires one reading and one sense group, simple tagged senses, and reconstruction of the lookup ignoring whitespace. Complex records are excluded from automatic scoring. Exact matches require every field, including ordered sense numbers and examples. Field errors count affected entries. The missing-character check ignores spaces, Chinese full stops and example separators. It cannot detect reordering or all omissions. A report lists unscored records, mismatches and possible loss. Compare only identical captures with unchanged annotations.

For other dictionaries or ambiguous cases, work on a copy of the capture. Annotate independently from the raw text and XML, then review against the source. Add a `reviewed` object to each confirmed row using this synthetic example as a guide.

```json
{"pronunciation":"cí","sections":{},"senses":[{"number":"","pos":"名","definition":"示例","examples":["好词"]}]}
```

A reviewed row overrides automatic labels. Leave uncertain records without a reviewed key. Keep evidence files separate from capture files.

## First run

SDCC 1.1, seed 42, 1,000 successful lookups. Exact matches before and after the initial parser changes are shown against aligned references.

| Split | Scored / sampled | Before | After | Possible omissions before / after |
|---|---:|---:|---:|---:|
| Development | 511 / 600 | 484 | 500 | 18 / 0 |
| Validation | 149 / 200 | 137 | 143 | 9 / 0 |
| Holdout | 167 / 200 | 156 | 161 | 4 / 0 |

No newly failing scored fields were detected. Six scored holdout entries still differed on definitions and examples. The other 33 holdout records lack aligned references. These numbers do not estimate accuracy for all entries.

NOAD 2.6 returned text for 200 sampled titles. Of 120 development records, 114 contained tagged definitions and 54 contained tagged examples under the inspected groups. These are tag counts only. A curated English preset still requires handling multiple readings, derivative entries, redirects and untagged material.

## Full corpus census and recovery

Run these from the project root. Inventory is needed on first setup and after dictionary updates. Reuse it when resuming an interrupted census.

```sh
python3 -m tools.inventory
python3 -m tools.census --workers 5
python3 -m tools.families
python3 -m tools.inspect_layout com.apple.dictionary.zh_CN.SDCC --rare --live
```

Run only one census at once. Rerunning it verifies SHA-256, bundle version, schema version and record counts. One atomic JSON file per database lives in datasets/analysis. summary.json tracks the current run, including errors. A stopped worker repeats only its unfinished database. The family comparison reads the current summary, so an interim comparison is partial. Check completed against expected and check failed and errors before using final totals.

The reader counts XML tags, attribute names, all class tokens, entries containing each class, and elements under explicitly hidden nodes. Paths use the first class token or tag. Layouts describe direct children of selected sense containers and entry roots, collapsing adjacent repeats. These are normalized signatures, not exhaustive XML trees. Paths and layouts include hidden elements. Examples give one-based record ordinals in that specific database. Use inspect_layout with --role se2 or --role msDict to examine nested layouts. Without --live it reads the local XML only. Avoid printing entire reference articles to chat.

Apple Dictionary uses 40 localized uncompressed databases. Include them in the census but omit them from the family comparison. The original sampling tool currently needs one non-localized Body.data.

## Structured lookup prototype

Run in separate processes from the repository root, after inventory.

```sh
python3 -m tools.benchmark_index SDCC --build
python3 -m tools.benchmark_index SDCC
python3 -m tools.benchmark_index NOAD --build
python3 -m tools.benchmark_index NOAD
```

SQLite stores block and record offsets under ignored datasets/index. Rebuild explicitly after updates. Each worker opens one session per batch, checking schema, bundle ID, version and Body.data SHA-256. Builds replace the index atomically. No Anki hook starts a build or opens a session.

Use `with lookup_batch(body, target, bundle, version, db.lookup) as lookup:` after selecting the matching dictionary. A hit returns a list of (kind, XML root) pairs. Missing words and unavailable or stale indexes use the supplied text lookup. For XML only, use `session` and `index.find(word)`. Exact titles precede visible inf span candidates in source order. These candidates may belong to nested senses. No stemming, case folding or inferred forms. Cross-references stay intact. Inspect a local target via `index.find(record_id, by_id=True)` after checking its bundle. Empty titles, including 40 SDCC records and 27 NOAD XHTML articles, are excluded from word lookup.

| Source | Index bytes | Build seconds | Open + first hit ms | Median / p95 ms | Queries/s | Peak lookup process MiB |
|---|---:|---:|---:|---:|---:|---:|
| SDCC 1.1 | 4,730,880 | 1.18 | 5.30 | 0.131 / 0.160 | 7,357 | 30.8 |
| NOAD 2.6 | 10,432,512 | 3.24 | 12.52 | 0.156 / 0.201 | 6,067 | 34.8 |

One local run, fresh Python process with OS caches left intact. Startup includes fingerprinting and first XML lookup, excluding imports and bundle discovery. Bulk timings include decompression and XML parsing for 2,000 seeded distinct titles. Peak RSS includes Python and title sampling. NOAD had 14,341 explicit form associations. These measurements do not establish semantic accuracy or Anki performance.

## SDCC field audit and visual review

Run `python3 -m tools.sdcc` against the inventoried SDCC bundle. Under datasets/step5, sdcc.json groups issues by path and gives sample record ordinals. sdcc.jsonl retains the ordered XML text and tail spans, field assignments and issues per record. Hidden subtrees and unowned spacing are excluded from visible fields. Unresolved content, images, ambiguous grouping or a failed ordered reconstruction defer the whole record. Field reconstruction ignores whitespace, Chinese full stops and pipe separators. Structural candidates still need visible lookup checks. Never use this report as independent ground truth.

Run `python3 -m tools.review_sdcc` on datasets/xiandai/dev.json. Open datasets/step5/review.html locally. Compare the DictionaryServices capture with the current text parser and the XML candidate, first combined and then with only definitions or examples selected. Differences appear first. The XML candidate requires the visible XML text to match the capture ignoring whitespace. Existing automatic references use the same tags and measure consistency only. Keep fresh independent annotations separate from this review.

Run `python3 -m tools.score_sdcc datasets/step5/fresh/reviewed.json` to compare text and XML candidates on reviewed annotations only. The primary score is exact entries divided by all reviewed entries, including misses and fallback in the denominator. Coverage counts returned candidates, including wrong ones. Report unreviewed cases separately. Entry-wide variants, register and cross-reference text use sections keys variants, register and cross_reference in the prototype. A review set selected for clarity cannot establish population accuracy. Reserve a representative unseen sample before tuning learned models or rules.

## SDCC duplicate titles

After building the SDCC 1.1 index, run `python3 -m tools.sdcc_duplicates --capture` once with local DictionaryServices access. This creates datasets/step5/duplicates.jsonl containing one raw lookup per duplicated title and every exact XML candidate. Run `python3 -m tools.sdcc_duplicates` to replay offline. Selection requires exactly one whitespace-normalized visible match, including candidates whose structure is unsupported. An ambiguous match, an unsupported match or a different returned headword defers the lookup. The recorded homograph marker must agree with the headword attribute. It stays separate from sense numbers. Sense-specific links use cross_reference on the corresponding sense, including redirect-only senses. Entry-wide links stay in sections.

Use `python3 -m tools.score_sdcc datasets/step5/reviewed_duplicates.json` for the independently annotated short duplicate queries. This diagnostic set deliberately targets difficult headwords. It does not estimate general accuracy.

Visible SDCC compounds have their own headword, pronunciation, shared POS, sections and senses in subentries. A compound underneath a numbered sense stays on that sense. A trailing seealso link targeting the parent headword belongs to the parent. Hidden placeholders are excluded. With the duplicate capture present, `python3 -m tools.review_sdcc` also writes datasets/step5/compound_preview.html. Compare selected annotations with `python3 -m tools.score_sdcc datasets/step5/reviewed_compounds.json`. These seven cases informed link handling and are regression checks, not holdout results.

## English field baseline

Run `python3 -m tools.noad` with the inventoried New Oxford American Dictionary and datasets/oxford/dev.json. The ignored datasets/step5/noad.json contains full-corpus counts, representative one-based ordinals for each issue, and the development comparison. Each field occurrence has a scope of enclosing group IDs. Group metadata identifies sense groups, subsenses, variants and subentries. Ordered spans retain inline text and tails. Explicitly hidden text and IPA are omitted from the display comparison for this capture. IPA remains available separately.

Mapped means no unresolved text or flagged structure under the current role rules, with headword and definition present. It does not guarantee correct field boundaries or complete sense association. Visible comparison ignores whitespace. Neither check establishes semantic accuracy. Use independently reviewed entries before considering a preset.

## Oxford bilingual audit and visual review

For a fresh setup, capture with `python3 -m tools.sample --dict 牛津英汉汉英词典 --out datasets/step5/bilingual --count 300 --seed 675`. Reuse existing captures. Run `python3 -m tools.bilingual` to scan the installed bundle and compare the development split. Run `python3 -m tools.noad` and then `python3 -m tools.review_oxford` for offline review pages in datasets/step5/noad.html and datasets/step5/bilingual/audit.html. These show DictionaryServices alongside proposed fields and group paths, with unaligned entries first.

The bilingual direction rule uses the observed e_ and z_ record prefixes in Oxford 1.1. The language attribute alone was identical in both directions. A trg inside an exg is the example target. Pinyin stays separate from target text. Group IDs are local to a record. The optional reviewed.json under bilingual compares direction, ordered readings, POS, translations, example pairs and the one-based sense index of each example. The English review checks selected fields under datasets/step5/english, trimming outer whitespace and terminal periods. These short annotations are development spot checks. Structural mapping and visible text alignment are reported separately.

Oxford label groups and inflection groups keep modifiers and connectors in source order with their enclosing group IDs. Longer restrictions on individual forms are retained verbatim as inflection notes. The bilingual audit reports direct translation coverage separately from structural mapping. When a direct translation is absent, the report distinguishes translated phrases, expansions, contextual notes and cross-references. These categories describe the main available content. Additional labels or links may coexist. Never fill a direct translation from one of these categories automatically.

For a mismatched development lookup, matching_records lists source records whose complete visible text matches after removing whitespace. The comparison is diagnostic only. An unaligned title remains deferred even when its text matches a different record. The offline HTML shows candidate titles for inspection.

## Complex meanings and flagged examples

Run `python3 -m tools.sense_checks` after both Oxford audits. The local datasets/step5/sense_checks.json contains manually selected text fragments from raw development lookups. Each row lists the expected part of speech, a meaning fragment, and the ordered example fragments for that meaning. The checker uses the nearest enclosing meaning and inherits grammar from its ancestors. It compares counts and anchor placement, not every character. See sense_results.json. These development checks are separate from the holdout.

The bilingual audit keeps source phrases, translations, glosses and references in separate lists per example group. A gloss or reference does not fill a translation field. An example lacking any linked explanation stays deferred. Visible inline images also require review, including images inside known text fields. When datasets/step5/bilingual/exception_lookups.json is present, the audit replays the original flagged records and tools.review_oxford writes exceptions_review.html. Check both issues and visible alignment. The audit can map an XML record even when DictionaryServices returns a different headword.

## SDCC image and nested sense checks

The structural audit defers visible img elements even inside otherwise mapped notes and definitions. A DictionaryServices text match can still omit an image-based character. Keep such records out of automatic structured extraction. For the recorded local comparison, `python3 -m tools.review_sdcc` replays sdcc_flag_lookups.json when present and writes datasets/step5/sdcc_flags.html. The review covers 475 original exceptions plus 225 previously accepted records with image content. It distinguishes mismatched visible text from unsupported structure.

Lettered or numbered subdivisions of a meaning stay in subsenses with their own examples. See-below lists are cross-references. ASCII headwords containing letters can lack a pronunciation tag. Copyright and gloss text are separate sections. These fields are development-only and are not yet routed to Anki.

## Direction-specific lookup

Run `python3 -m tools.directions` from the inventory, then `python3 -m tools.probe_directions` with local DictionaryServices access. The first command counts exact title overlap and samples up to 12 unique titles per direction plus 12 shared titles per dictionary. The second compares complete captured strings and writes datasets/step5/directions/report.md. Probes assess lookup selection only. XML formatting differences can prevent a match.

For a development index session, call `index.exact(word, direction)` using a direction from the report. This returns XML roots for that exact spelling and direction in source order. No inflection, case folding, opposite-language lookup or text fallback is applied. An empty list means there is no confirmed match. Use the direction selected for the card, since language metadata and spelling alone can be ambiguous. The record-ID conventions are specific to the observed versions. Verify them again after updates.

## Alternate spellings in Punjabi and PONS

Run `python3 -m tools.audit_keys` to rebuild and verify both development indexes, followed by `python3 -m tools.audit_keys --live` to compare a bounded sample of unambiguous forms with DictionaryServices. Reports are under datasets/step5/directions. Counts are key-to-record associations. Several associations can share a word. The live probe excludes ambiguous and exact-shadowed keys.

Use `index.directional(word, direction)` for ordered (match kind, XML root) pairs. Exact titles for that direction win. Otherwise this checks Punjabi paired script headwords, PONS normalized attributes and supported optional forms. Paired French plural markers are expanded together. Multiple candidates stay separate. Use `index.exact` for title-only results. Neither path guesses the reverse direction. Existing text lookup and Anki routing are unchanged.

Run `python3 -m tools.ambiguity` after building both indexes to compare ambiguous alternate keys with local DictionaryServices. The reports in datasets/step5/directions distinguish a unique visible match from the learner's intended sense. Preserve every candidate even when macOS consistently shows the first one.

## WISDOM 1.1

Use `python3 -m tools.wisdom` with the WISDOM sample in datasets/step5/wisdom to compare development XML with captured text. The comparison tests the full text first, then sets aside secondary hgSub1 headers marked with priority 2. The report retains those notes separately. This exception applies only to WISDOM.

Run with `--live` to probe optional spellings, then `--index` to compare the directional index against optional.json. Use `--validate` for the validation split and live alternate probes on missing titles. Inspect validation_checks.json separately from index_checks.json. A successful alternate probe establishes that the spelling can retrieve the entry. Exact title precedence can still select another article in the index.

## Tracing unexpected lookup results

Rebuild the Punjabi index with `python3 -m tools.audit_keys` for schema 4. The optional `index.directional(word, direction, include_secondary=True)` keeps default candidates first, then includes alternate spellings shadowed by exact titles and explicit Punjabi header variants. This is for review. Never assume the first candidate reflects the intended sense.

After the ambiguity and WISDOM checks, run `python3 -m tools.trace_lookup` to compare unexpected results with every complete XML entry in the three local dictionaries. See datasets/step5/directions/*.trace.json for source matches, default and expanded candidate IDs. A recovered result means a unique visible match occurs somewhere in the expanded list. It does not establish automatic selection accuracy.

## Layout and pronunciation checks

Run `python3 -m tools.layout_checks` after the census with local DictionaryServices access. It caches each source under datasets/step5/layouts by body hash. One example per distinct top-level layout is deliberately biased toward early entries and rare structures. `python3 -m tools.trace_layouts` checks early entries and matching titles for evidence of alternative results. A match within this search does not establish uniqueness in the entire dictionary. It also compares WISDOM secondary headers, NOAD IPA and 五南國語活用辭典 compound lists separately. Image examples stay deferred.

After `python3 -m tools.sdcc`, run `python3 -m tools.check_remaining` on the saved exception capture to compare mismatches against all text ledgers. `python3 -m tools.review_sdcc` renders the field comparisons.

The NOAD 2.6 pronunciation option targets one displayed respelling. `python3 -m tools.check_respelling all` compares the rule against XML-derived display text, which differs from live selection. Use `python3 -m tools.check_respelling dev --folder datasets/step5/respelling` for saved lookups. The validation and holdout reports for seed 679 are complete. Reserve new data for future changes.

## Isolated Anki integration

Build with `python3 build_package.py`. With Anki's bundled Python and app_packages on PYTHONPATH, run `tests/smoke_dialogs.py` and `tests/smoke_anki.py dist/mmdl.ankiaddon`. The latter creates a temporary collection, uses a synthetic dictionary and executes the bulk operation synchronously. It verifies native undo without opening the user's profile.

Run `python3 -m tools.paired_checks` with the local bilingual validation capture and independently labeled validation_anchors.json. Each expected meaning carries its own ordered source and translation fragments. The comparison also checks part of speech and flags swapped translations. These selected checks do not measure accuracy across all dictionary entries.

## Frequency tests after packaging

Use `python3 -m tools.frequency_lists` once to download FrequencyWords 2018 and Google English plain-text lists. Source URLs and checksums stay in datasets/frequency/sources.json. For later runs use the cached files. With Anki's bundled Python and app_packages on PYTHONPATH, run `-m tools.frequency_anki dist/mmdl-guided.ankiaddon`. This needs local DictionaryServices, the tested sources and a temporary collection. It samples 100 rows containing letters without replacement in each original rank band (1–500, 501–5,000 and 5,001–10,000). The same inputs exercise multiple output formats. No language detection or stemming is applied to the lists.

Run `python3 -m tools.frequency_review` with existing NOAD and SDCC indexes, then `python3 -m tools.frequency_report`. Open datasets/frequency/report.html for counts, examples and field comparisons. The editor hook writes to a new Basic note, then the harness saves it, reloads it and checks Anki's answer HTML. Whole-entry checks compare escaped raw text. For structured fields the XML comparison requires a unique matching source. It cannot prove semantic correctness, and uses the existing renderer for selected Chinese fields. Preserve a copy of the JSON reports and JSONL outputs before comparing a new build.

## Whole entries across all installed languages

Run `python3 -m tools.language_lists` after the original frequency downloads. This uses FrequencyWords 2018 for 40 languages, the Leipzig Wikipedia 2021 10K word tables for eight and counts Han tokens on speaker lines in the HKCanCor files bundled in PyCantonese 3.4.0 for Cantonese. The wheel is read as a data archive only. Download URLs and list hashes are in datasets/frequency/languages/sources.json.

Run `-m tools.language_anki dist/mmdl-guided.ankiaddon` with Anki's Python and app_packages as above. Requires the installed dictionary inventory and previous layout captures. Then run `python3 -m tools.language_report`. The report compares 100 items per rank range (1–500, 501–2,000 and 2,001–4,500) on the same 49 source language choices and 124 guided pairs. English is the default target when offered. Every route uses whole-entry format for comparison. The controls cover all 84 non-Apple dictionaries using titled examples. Counts measure returned text, editor routing, saved HTML and answer inclusion. They cannot establish that the selected meaning is right, that the text is visually readable or that translated output is in the requested language.

## Universal field checks

1. Run `python3 -m tools.universal_audit --workers 5` to verify the complete text ledger and collect structural counts for each installed database. The cached identity includes the body digest, version and parser digest. Each database writes a separate report under datasets/universal.
2. Run `python3 -m tools.universal_replay` after the all-language whole-entry run. This first-pass structural comparison checks direction, article matching and definition availability. A redirect can contribute a definition when the initial article has none. A separate count measures when the chosen XML text differs from the plain answer. Neither alignment nor availability proves meaning.
3. Use `python3 -m tools.universal_checks` for the previous Oxford review sets and `python3 -m tools.universal_anchors` for the raw frequency examples labeled in datasets/universal/anchors.json. These are selected checks. Preserve fresh, independent data for future evaluation.
4. Run `python3 build_package.py --output dist/mmdl-fields.ankiaddon`. With Anki Python and app_packages, run `-m tools.universal_anki dist/mmdl-fields.ankiaddon --preview --controls` to check direction switching and all 84 sources. Run it again without the two flags for the 124 frequency routes. The add-on is loaded from the archive. Only a disposable collection is used.
5. Run `python3 -m tools.universal_report` to generate datasets/universal/review.html. Each dictionary has layout examples. Recommended dictionaries also include the frequency counts and selected unresolved cases. Inspect the differences before concluding that an entry is correct.

The runtime only uses the installed dictionaries and Python's standard library plus Anki. Never package local captures, development indexes or verification reports.

Run the regional checks with `python3 -m tools.east_asia_review` and `python3 -m tools.south_asia_review`. The first preserves aligned headers, readings and forms for local review. The second compares primary fields before and after hiding compound and derivative blocks. A zero count only clears the specific layouts checked. The local HTML report includes examples from saved definition fields, including linked entries when available. Run the full Anki pass on the current archive before generating it.

The universal report compares SHA-256 digests of ordered definition HTML, including blank rows, between replay and the packaged Anki editor. Rerun both after changing extraction. Source differences are classified separately from redirects. A full-text match after accounting for a secondary header or hidden compound list explains display behavior only. Use `python3 -m tools.east_asia_misses` for Thai, Cantonese and Korean miss categories. Captures remain local.

After the standard frequency run, use Anki Python with `-m tools.frequency_anki dist/mmdl-fields.ankiaddon --chinese-parts` to exercise each field independently. Run `python3 -m tools.frequency_review`, `python3 -m tools.chinese_fields_review` and `python3 -m tools.chinese_parts_report`. The latter verifies saved field outputs against the renderer and creates datasets/frequency/chinese_parts/review.html. The XML check compares the combined POS, definitions and examples including lettered submeanings. A combined match alone cannot prove correct sense selection.

Run `python3 -m tools.sdcc_comparison` after the Chinese preset frequency pass. This compares normalized ordered field lists and checks sense register placement separately. With Anki Python, `-m tools.universal_anki dist/mmdl-fields.ankiaddon --readings` exercises the paired reading fields, old selections, the Chinese XML path and scoped Korean examples. Then run `python3 -m tools.reading_report` for local comparisons at datasets/universal/readings.html. The report uses the archive hash from the focused run.

## Chinese compact export experiment

Run `python3 -m tools.compact_review` for the existing 300-word sample, or supply `--words path/to/words.txt` with one simplified Chinese word per line for a local custom review. Open datasets/universal/context/compact.html or custom.html. Approvals are in memory for the current tab. The TSV exports only approved Basic notes, with HTML in the answers. The bulk action accepts every word with one displayed choice. Excluded senses, unresolved titles and missed dictionary records may still exist. With bundled Anki Python, run `-m tools.compact_smoke` on the sample page to exercise selection and verify all 202 exported notes in a temporary collection. To verify a specific file independently run `-m tools.compact_import path/to/export.tsv`.

## Choosing a headword from context

The [synthetic examples](../tests/fixtures/context_pairs.json) pair words that have different meanings in different sentences. For example, *freezing* intensifies *cold* in one sentence and describes a pond turning to ice in another. The experiment checks which dictionary headword a lookup selects. It does not score the meaning within the entry.

With the Oxford English–Chinese dictionary installed and a local inventory from `python3 -m tools.inventory`, run `python3 -m tools.context_lab --capture` to collect missing lookups and score the examples. To reuse a complete capture, omit `--capture`. Run `python3 -m tools.context_candidates` to inspect alternative entries. Captures and reports stay under `datasets/universal/context/`. Keep the scored examples out of future tuning evaluations.

## Checking a new release archive

With the language_anki inputs present and Anki's bundled Python and app_packages on PYTHONPATH, run `python3 -m tools.formatted_anki --archive dist/mmdl.ankiaddon --out datasets/release/formatted`. Use a fresh output directory to retain prior runs. Inspect run.json for the package hash and route counts. The command exits with a failure on changed raw text, lost text or technical errors. Compare the number of routes with the expected input inventory. Run `sh tests/release.sh --desktop` from the root for a smaller test that needs no captures.

## Complete-entry comparison

With the language_anki captures available and the tested build at dist/mmdl-formatted.ankiaddon, run these from the project root with Anki Python and its app_packages on PYTHONPATH. Use a graphical desktop for the last step.

```sh
mkdir -p datasets/formatted/original
for file in formatter.py profiles.py packs.py entry_parser.py; do
  git show "d5995af:$file" > "datasets/formatted/original/$file"
done
python3 -m tools.formatted_anki
python3 -m tools.formatted_report
python3 -m tools.formatted_smoke
```

Review datasets/formatted/run.json for lookup counts and preservation, cards.html for side-by-side examples and the PNGs for desktop rendering. The historical comparison reruns the early formatter on the same input. Keep these files local.
