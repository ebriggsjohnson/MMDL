"""Curated dictionary routing tests, without a running Anki instance."""
import importlib
import json
import sys
import types
from html import escape
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).parents[1]
package = types.ModuleType("routing_core")
package.__path__ = [str(ROOT)]
sys.modules["routing_core"] = package
lookup = importlib.import_module("routing_core.lookup")
editor = importlib.import_module("routing_core.editor")
profiles = importlib.import_module("routing_core.profiles")
formatter = importlib.import_module("routing_core.formatter")

fill = importlib.import_module("routing_core.fill")


def test_explicit_empty_routes_never_trigger_field_guessing():
    config = {"note_types": {"Vocabulary": {"connections": []}}}
    assert fill.connections_for(config, "Vocabulary") == []
    assert fill.connections_for(config, "Other") == []


def test_unknown_dictionary_preserves_text_and_escapes_html():
    data = json.loads((ROOT / "tests/fixtures/whole_entry.json").read_text())
    for sample in data["entries"]:
        backend = Mock()
        backend.lookup.return_value = sample["raw"]
        result = lookup.run_connection({"dict_name": "Unknown", "parts": ["definitions"]},
                                       sample["word"], backend)
        assert result == '<span class="def">' + escape(sample["raw"]) + '</span>'
        backend.lookup.assert_called_once_with(sample["word"])


def test_curated_pack_regression_samples():
    parser = importlib.import_module("routing_core.entry_parser")
    data = json.loads((ROOT / "tests/fixtures/xiandai_hanyu.json").read_text())
    for sample in data["entries"]:
        entry = parser.parse_entry(sample["word"], sample["raw"], profiles.CHINESE_SAMPLE)
        assert entry.pronunciation == sample["pronunciation"]
        assert sample["definition_contains"] in entry.senses[0].definition
    assert profiles.default_profile_id_for_dict("Other 汉语 dictionary") == "whole_entry"


def test_empty_parts_produce_no_markup():
    assert formatter.format_macos_entry("word", "word ①one ②two", set()) == ""


def test_core_hook_preserves_previous_addon_changes(monkeypatch):
    monkeypatch.setattr(editor, "_cfg", lambda: {"auto_generate": False})
    assert editor.on_editor_did_unfocus_field(True, None, 0) is True
    assert editor.on_editor_did_unfocus_field(False, None, 0) is False


def test_book_click_updates_all_open_editors(monkeypatch):
    first, second, closed = Mock(), Mock(), Mock(web=None)
    monkeypatch.setattr(editor, "_editors", {first, second, closed})
    sync = Mock()
    monkeypatch.setattr(editor, "_sync_button_state", sync)
    monkeypatch.setattr(editor, "tooltip", Mock())
    manager = Mock()
    monkeypatch.setattr(editor, "mw", types.SimpleNamespace(addonManager=manager))
    manager.getConfig.return_value = {"overwrite_existing": False}
    editor._on_toggle_clicked(first)
    manager.writeConfig.assert_called_once_with("routing_core", {
        "auto_generate": False, "overwrite_existing": False,
    })
    assert {call.args[0] for call in sync.call_args_list} == {first, second}


def test_closed_editor_cannot_block_other_toolbar_updates(monkeypatch):
    closed, live = Mock(note=None), Mock(note=None)
    closed.web.eval.side_effect = RuntimeError("window closed")
    monkeypatch.setattr(editor, "_editors", [closed, live])
    monkeypatch.setattr(editor, "_cfg", lambda: {})
    editor.refresh_buttons()
    live.web.eval.assert_called_once()


def test_only_matching_curated_presets_are_available():
    assert list(profiles.available_profiles("Unknown")) == ["whole_entry", "formatted", "compact"]
    assert list(profiles.available_profiles("现代汉语规范词典")) == ["xiandai_hanyu_sample", "whole_entry", "formatted", "compact"]


def test_connections_to_one_dictionary_keep_independent_formats():
    backend = Mock()
    backend.lookup.return_value = "sample noun an example ▸ a short sentence"
    cfg = {"dictionaries": {"Test": {"enabled": True}}}
    plain = {"dict_name": "Test", "profile": "whole_entry"}
    compact = dict(plain, profile="compact")
    assert "<details>" in lookup.run_connection(compact, "sample", backend, cfg)
    assert "<details>" not in lookup.run_connection(plain, "sample", backend, cfg)


def test_disabled_or_unnamed_dictionary_never_runs():
    backend = Mock()
    assert lookup.run_connection({"dict_name": ""}, "word", backend) == ""
    cfg = {"dictionaries": {"Test": {"enabled": False}}}
    assert lookup.run_connection({"dict_name": "Test"}, "word", backend, cfg) == ""
    backend.lookup.assert_not_called()


def test_noad_respelling_is_optional_and_does_not_fill_uncertain_values():
    name = "New Oxford American Dictionary"
    assert list(profiles.available_profiles(name)) == ["whole_entry", "formatted", "compact", "noad_respelling"]
    assert profiles.profile_parts(profiles.NOAD_RESPELLING) == ["pronunciation"]
    backend = Mock()
    for row in json.loads((ROOT / "tests/fixtures/noad.json").read_text())["entries"]:
        backend.lookup.return_value = row["raw"]
        conn = {"dict_name": name, "parts": ["pronunciation"], "profile": "noad_respelling"}
        result = lookup.run_connection(conn, row["word"], backend)
        if row["expected"]:
            assert 'class="pronunciation"' in result and row["expected"] in result
            assert "synthetic" not in result
        else:
            assert result == ""
        assert escape(row["raw"]) in lookup.run_connection({"dict_name": name}, row["word"], backend)


def test_formatted_connection_is_automatic_and_does_not_need_xml():
    backend = Mock()
    backend.lookup.return_value = "sample noun ① short ▸ one example"
    result = lookup.run_connection({"dict_name": "Any dictionary", "profile": "formatted",
                                    "parts": ["definitions"]}, "sample", backend)
    assert 'class="mmdl-entry"' in result and "one example" in result
    backend.lookup.assert_called_once_with("sample")
    backend.list_dictionary_details.assert_not_called()


def test_compact_connection_keeps_the_remaining_text():
    backend = Mock()
    backend.lookup.return_value = "sample noun specimen ▸ a sample"
    result = lookup.run_connection({"dict_name": "Any dictionary", "profile": "compact"}, "sample", backend)
    assert "specimen" in result.split("<details>")[0]
    assert "a sample" in result.split("<details>")[1]


def test_field_word_decodes_entities_after_stripping_editor_markup():
    assert lookup.field_word(" <b>A</b> &amp; &lt;B&gt;&nbsp;") == "A & <B>"
    assert lookup.field_word("<br>") == ""


def test_fill_checks_both_fields_and_protects_media_before_lookup():
    backend = Mock()
    note = {"Front": "sample", "Back": '<img src="mine.png">'}
    for source, target in [
        ("Front", "Front"), ("Missing", "Back"), ("Front", "Missing"), ("Front", "Back")
    ]:
        conn = dict(input_field=source, output_field=target, dict_name="Demo")
        assert not fill.fill_connection(note, conn, backend, {}, overwrite=False)
    backend.lookup.assert_not_called()
    assert note["Back"] == '<img src="mine.png">'


def test_overwrite_never_clears_an_answer_or_reports_a_noop():
    backend = Mock()
    conn = dict(input_field="Front", output_field="Back", dict_name="Demo")
    note = {"Front": "word", "Back": "kept"}
    backend.lookup.side_effect = [None, "new", "new"]
    assert not fill.fill_connection(note, conn, backend, {}, overwrite=True)
    assert note["Back"] == "kept"
    assert fill.fill_connection(note, conn, backend, {}, overwrite=True)
    assert note["Back"] == '<span class="def">new</span>'
    assert not fill.fill_connection(note, conn, backend, {}, overwrite=True)


def test_editor_runs_all_matching_connections_even_if_prior_hook_changed_note(monkeypatch):
    class Note(dict):
        def note_type(self):
            return {"name": "Basic", "flds": [{"name": k} for k in self]}

    note = Note(Front="hello", Back="", Extra="")
    routes = [dict(input_field="Front", output_field=name, dict_name="Demo")
              for name in ("Back", "Extra")]
    config = {"note_types": {"Basic": {"connections": routes}}}
    read_config = Mock(return_value=config)
    monkeypatch.setattr(editor, "_cfg", read_config)
    backend = Mock()
    backend.lookup.side_effect = ["one", "two"]
    monkeypatch.setattr(package, "_get_macos_dict", lambda: backend, raising=False)
    assert editor.on_editor_did_unfocus_field(True, note, 0)
    assert "one" in note["Back"] and "two" in note["Extra"]
    read_config.assert_called_once_with()


def test_cli_converts_then_retries_the_original_spelling(monkeypatch, capsys):
    import cli
    from unittest.mock import call

    backend = Mock()
    backend.lookup.side_effect = [None, "學習 xuéxí 动 示例。"]
    monkeypatch.setattr("dict_lookup.MacOSDictionary", lambda: backend)
    monkeypatch.setattr(sys, "argv", ["cli.py", "--dict", "现代汉语规范词典", "學習"])
    cli.main()
    backend.select_dictionary.assert_called_once_with("现代汉语规范词典", partial=True)
    assert backend.lookup.call_args_list == [call("学习"), call("學習")]
    assert "示例" in capsys.readouterr().out
