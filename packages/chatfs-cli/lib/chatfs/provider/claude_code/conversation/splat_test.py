"""Who wrote each record, and that each renders as what it is."""

import pytest
from chatfs.provider.claude_code.conversation.splat import render_record, sender_of
from typed_json import JsonObject, JsonValue


def user(content: JsonValue, **fields: JsonValue) -> JsonObject:
    return {"type": "user", "message": {"content": content}, **fields}


def assistant(*blocks: JsonValue) -> JsonObject:
    return {"type": "assistant", "message": {"content": list(blocks)}}


QUEUED: JsonObject = {
    "type": "attachment",
    "attachment": {
        "type": "queued_command",
        "prompt": "also this",
        "origin": {"kind": "human"},
    },
}
RESULT: JsonObject = {
    "type": "tool_result",
    "tool_use_id": "t1",
    "content": "# not a heading",
}


class DescribeSenderOf:
    @pytest.mark.parametrize(
        ("record", "sender"),
        [
            (user("hi", origin={"kind": "human"}), "user"),
            (user("hi"), "user"),
            (user("<bash-input>ls</bash-input>"), "user"),
            (user("<bash-stdout>a</bash-stdout><bash-stderr></bash-stderr>"), "system"),
            (user("hi", origin={"kind": "peer"}, isMeta=True), "peer"),
            (user("a skill's body", isMeta=True), "system"),
            (user("so far...", isCompactSummary=True), "system"),
            (user([RESULT]), "tool"),
            (QUEUED, "user"),
            ({"type": "attachment", "attachment": {"type": "date"}}, "system"),
            ({"type": "system", "subtype": "turn_duration"}, "system"),
            (assistant(), "assistant"),
        ],
    )
    def it_reserves_user_for_a_person(self, record: JsonObject, sender: str):
        assert sender_of(record) == sender


class DescribeRenderRecord:
    def it_passes_prose_through(self):
        assert render_record(user("hi"), {}) == "hi"
        assert render_record(assistant({"type": "text", "text": "yo"}), {}) == "yo"

    def it_shows_a_prompt_typed_while_claude_worked(self):
        assert render_record(QUEUED, {}) == "also this"

    def it_undoes_command_markup(self):
        assert (
            render_record(user("<bash-input>ls</bash-input>"), {}) == "```\n! ls\n```"
        )
        assert (
            render_record(
                user(
                    "<command-message>x</command-message>\n<command-name>/x</command-name>"
                    + "\n<command-args>now</command-args>"
                ),
                {},
            )
            == "/x now"
        )

    def it_labels_a_tool_call_with_what_it_is_about(self):
        call: JsonObject = {
            "type": "tool_use",
            "name": "Read",
            "input": {"file_path": "/a<b>"},
        }
        rendered = render_record(assistant(call), {})
        assert "<summary>🛠️ Read — /a&lt;b&gt;</summary>" in rendered

    def it_names_and_fences_a_tool_result(self):
        rendered = render_record(user([RESULT]), {"t1": "Bash"})
        assert 'type="tool_result" tool="Bash"' in rendered
        assert "```\n# not a heading\n```" in rendered

    def it_outfences_a_result_that_contains_a_fence(self):
        rendered = render_record(user([{**RESULT, "content": "```\nx\n```"}]), {})
        assert "````\n```\nx\n```\n````" in rendered

    def it_marks_a_compaction_summary(self):
        rendered = render_record(user("so far...", isCompactSummary=True), {})
        assert rendered.startswith('<details type="compaction">')

    def it_shows_what_it_does_not_recognize(self, capsys: pytest.CaptureFixture[str]):
        rendered = render_record(assistant({"type": "novel", "x": 1}), {})
        assert '<details type="unmodeled">' in rendered
        assert "novel" in capsys.readouterr().err

    def it_never_renders_nothing(self):
        assert render_record(assistant({"type": "text", "text": ""}), {}) == "*(empty)*"
