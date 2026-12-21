"""Tests for the text parser and its dictionary-specific profiles."""

import entry_parser
import formatter
import profiles

parse_entry = entry_parser.parse_entry
CHINESE = profiles.CHINESE_SAMPLE


# ------------------------------------------------------------------ #
#  Chinese sample profile (the built-in worked example)                #
# ------------------------------------------------------------------ #

class TestChineseProfile:
    def test_multi_sense_entry(self):
        raw = "学习 xuéxí ①动 从阅读获得知识。她在学习钢琴。 ②名 学习的行动。"
        entry = parse_entry("学习", raw, CHINESE)

        assert entry.pronunciation == "xuéxí"
        assert len(entry.senses) == 2
        assert entry.senses[0].number == "①"
        assert entry.senses[0].pos == "动"
        assert entry.senses[0].definition == "从阅读获得知识"
        assert entry.senses[0].examples == ["她在学习钢琴"]
        assert entry.senses[1].pos == "名"
        assert entry.senses[1].definition == "学习的行动"

    def test_single_sense_no_markers(self):
        # When there are no ①② markers, the whole text is one sense.
        entry = parse_entry("汉语", "汉语 hànyǔ 名 汉民族的语言。", CHINESE)

        assert len(entry.senses) == 1
        assert entry.senses[0].pos == "名"
        assert entry.senses[0].definition == "汉民族的语言"

    def test_usage_notes_section(self):
        raw = "规矩 guīju ①名 准则法则。 用法说明 与规则的使用有别。"
        entry = parse_entry("规矩", raw, CHINESE)

        assert entry.sections == {"usage_notes": "与规则的使用有别。"}
        # The section must not leak into the definition.
        assert "与规则" not in entry.senses[0].definition

    def test_pipe_separated_examples(self):
        raw = "学习 xuéxí ①动 获得知识。她在学习。|认真学习很重要。"
        entry = parse_entry("学习", raw, CHINESE)

        assert entry.senses[0].examples == ["她在学习", "认真学习很重要"]

    def test_elaboration_stays_in_definition(self):
        # Text after 。 without the headword/～/| is more definition,
        # not an example.
        raw = "儿童 értóng 名 虚构场景中的一个角色。本例还包含第二句。"
        entry = parse_entry("儿童", raw, CHINESE)

        assert entry.senses[0].examples == []
        assert "本例还包含第二句" in entry.senses[0].definition

    def test_hyphenated_and_apostrophe_pinyin(self):
        # Real 现代汉语规范词典 punctuation inside readings. If the pinyin
        # pattern rejects any of these the match fails outright and the
        # reading leaks into the definition.
        idiom = parse_entry(
            "光彩夺目",
            "光彩夺目 guāngcǎi-duómù 演示带连字符的读音。",
            CHINESE,
        )
        assert idiom.pronunciation == "guāngcǎi-duómù"
        assert "guāng" not in idiom.senses[0].definition

        daughter = parse_entry(
            "女儿", "女儿 nǚ'ér 名 示例中的家庭角色。", CHINESE
        )
        assert daughter.pronunciation == "nǚ'ér"
        assert daughter.senses[0].pos == "名"

    def test_cross_reference_marker_is_not_a_sense_marker(self):
        # 拥挤① means "see sense ① of 拥挤" — it's part of the definition,
        # not a sense marker for this entry. Reading it as one used to
        # discard "动 拥挤" and leave only the example sentence.
        raw = "挨挤 āijǐ 动 拥挤①。小星球在图上挨挤成一排。"
        entry = parse_entry("挨挤", raw, CHINESE)

        assert len(entry.senses) == 1
        assert entry.senses[0].pos == "动"
        assert entry.senses[0].definition == "拥挤①"
        assert entry.senses[0].examples == ["小星球在图上挨挤成一排"]

    def test_sense_marker_after_full_stop_without_space(self):
        # Some entries pack senses tight: "…定义一。②定义二"
        raw = "词 cí ①名 定义一。②名 定义二。"
        entry = parse_entry("词", raw, CHINESE)

        assert [s.number for s in entry.senses] == ["①", "②"]

    def test_empty_input(self):
        assert parse_entry("学习", "", CHINESE).is_empty()
        assert parse_entry("学习", None, CHINESE).is_empty()


# ------------------------------------------------------------------ #
#  Profile helpers                                                     #
# ------------------------------------------------------------------ #

class TestProfileHelpers:
    def test_chinese_profile_parts(self):
        assert profiles.profile_parts(CHINESE) == [
            "pinyin", "pos", "definitions", "examples", "usage_notes",
            "variants", "register", "cross_reference"
        ]

    def test_minimal_profile_still_has_definitions(self):
        bare = {"pronunciation_style": "none", "example_style": "none"}
        assert profiles.profile_parts(bare) == ["definitions"]

    def test_unknown_profile_id_falls_back_to_whole_entry(self):
        assert profiles.get_profile("no_such_id") is profiles.WHOLE_ENTRY

    def test_default_profile_guess(self):
        f = profiles.default_profile_id_for_dict
        assert f(None) == "whole_entry"
        assert f("现代汉语规范词典") == "xiandai_hanyu_sample"
        assert f("New Oxford American Dictionary") == "whole_entry"

    def test_part_label_prettifies_custom_parts(self):
        assert profiles.part_label("usage_notes") == "Usage notes (用法说明)"
        assert profiles.part_label("my_custom_part") == "My custom part"


def test_variant_or_register_before_first_sense_survives():
    for field, prefix in (("variants", "（異）"), ("register", "〈口〉")):
        entry = parse_entry("词", f"词 cí {prefix}①名 甲。②动 乙。", CHINESE)
        assert entry.pronunciation == "cí"
        assert [s.definition for s in entry.senses] == ["甲", "乙"]
        assert entry.sections[field] == prefix
        assert prefix in formatter.render_entry(entry, {field}, CHINESE)


def test_multiple_sentence_definition_before_examples():
    entry = parse_entry("常见", "常见 chángjiàn 形 经常见到。多指事物。常见问题 | 十分常见", CHINESE)
    assert entry.senses[0].definition == "经常见到。多指事物"
    assert entry.senses[0].examples == ["常见问题", "十分常见"]


def test_umlaut_and_pos_label():
    entry = parse_entry("略", "略 lüè 动 省去。", CHINESE)
    assert entry.pronunciation == "lüè"
    assert parse_entry("小型", "小型 xiǎoxíng 区别 较小的。", CHINESE).senses[0].pos == "区别"


def test_mention_of_section_name_in_definition():
    entry = parse_entry("说明", "说明 shuōmíng 名 包括用法说明在内的材料。", CHINESE)
    assert not entry.sections
    assert entry.senses[0].definition == "包括用法说明在内的材料"


def test_standalone_book_title_remains_an_example():
    entry = parse_entry("概论", "概论 gàilùn 名 概括的论述。《语言学概论》。", CHINESE)
    assert entry.senses[0].examples == ["《语言学概论》"]


def test_numbered_header_requires_headword_and_reading():
    from entry_parser import parse_entry
    profile = profiles.CHINESE_SAMPLE
    entry = parse_entry("甲", "甲 2 jiǎ ①名 示例。", profile)
    assert entry.pronunciation == "jiǎ" and entry.sections["homograph"] == "2"
    assert entry.senses[0].definition == "示例"
    for raw in ("甲 1 个例子。", "甲2 jiǎ 名 示例。", "乙 2 yǐ 名 示例。"):
        parsed = parse_entry("甲", raw, profile)
        assert not parsed.pronunciation and "homograph" not in parsed.sections


def test_chinese_header_and_reading_reference_stay_independent():
    entry = parse_entry("词", "词 cí （詞）〈口〉名 某个词。 用法说明 见“甲”。另见 cì。", CHINESE)
    assert entry.sections == {"variants": "（詞）", "register": "〈口〉",
                              "usage_notes": "见“甲”。", "cross_reference": "另见 cì。"}
    assert entry.senses[0].pos == "名"
    assert entry.senses[0].definition == "某个词"
    assert "见“甲”" not in formatter.render_entry(entry, {"cross_reference"}, CHINESE)
    assert "另见 cì。" in formatter.render_entry(entry, {"cross_reference"}, CHINESE)


def test_lettered_children_preserve_sense_numbers_and_examples():
    entry = parse_entry("词", "词 cí ①名 说明。②动a. 第一义。 b. 第二义。造词 | 用词", CHINESE)
    assert entry.senses[1].pos == "动"
    assert [s.definition for s in entry.senses[1].subsenses] == ["第一义", "第二义"]
    examples = formatter.render_entry(entry, {"examples"}, CHINESE)
    assert examples.count('<li value="2">') == 2
    assert 'type="a"' in examples and "用词" in examples and "第二义" not in examples
    definitions = formatter.render_entry(entry, {"definitions"}, CHINESE)
    assert "第一义" in definitions and "第二义" in definitions and "造词" not in definitions


def test_incomplete_letter_series_and_nonheader_parentheses_remain_visible():
    entry = parse_entry("词", "词 cí （泛指）一种说法。a. 甲 c. 丙", CHINESE)
    assert not entry.sections
    assert "（泛指）" in entry.senses[0].definition
    assert "c. 丙" in entry.senses[0].definition


def test_alternate_form_after_example_is_selectable():
    text = "词 cí ①名 示例。例词 也说词儿。②名 其余。"
    entry = parse_entry("词", text, CHINESE)
    assert entry.senses[0].examples == ["例词"]
    assert "①也说词儿。" in formatter.render_entry(entry, {"variants"}, CHINESE)
    direct = parse_entry("词", "词 cí 名 说明。也说词儿。", CHINESE)
    assert "也说词儿" in direct.senses[0].definition


def test_definition_continuation_before_examples():
    entry = parse_entry("词", "词 cí 名 语言单位。一般分为甲词和乙词。组词 | 造词", CHINESE)
    assert entry.senses[0].definition == "语言单位。一般分为甲词和乙词"
    assert entry.senses[0].examples == ["组词", "造词"]
