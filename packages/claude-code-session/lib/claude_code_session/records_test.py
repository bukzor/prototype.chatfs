"""What a record says about itself."""

from claude_code_session.records import (
    content_blocks,
    is_prompt,
    origin_kind,
    parse_records,
    session_title,
)
from typed_json import JsonObject


class DescribeParseRecords:
    def it_reports_a_half_written_last_line_instead_of_failing(self):
        records, malformed = parse_records(['{"type": "user"}\n', '{"type": "us'])
        assert (records, malformed) == ([{"type": "user"}], [2])


class DescribeContentBlocks:
    def it_reads_a_plain_string_as_one_text_block(self):
        record: JsonObject = {"message": {"content": "hi"}}
        assert content_blocks(record) == [{"type": "text", "text": "hi"}]


class DescribeOriginKind:
    def it_finds_the_author_of_a_prompt_typed_while_claude_worked(self):
        record: JsonObject = {
            "type": "attachment",
            "attachment": {"type": "queued_command", "origin": {"kind": "human"}},
        }
        assert origin_kind(record) == "human"


class DescribeIsPrompt:
    def it_excludes_tool_results_and_injected_text(self):
        prompt: JsonObject = {"type": "user", "message": {"content": "hi"}}
        result: JsonObject = {
            "type": "user",
            "message": {"content": [{"type": "tool_result"}]},
        }
        assert [is_prompt(r) for r in (prompt, result, {**prompt, "isMeta": True})] == [
            True,
            False,
            False,
        ]


class DescribeSessionTitle:
    def it_prefers_the_users_own_title_and_the_newest(self):
        assert (
            session_title(
                [{"customTitle": "old"}, {"customTitle": "mine"}, {"aiTitle": "auto"}]
            )
            == "mine"
        )

    def it_falls_back_to_the_generated_title(self):
        assert session_title([{"aiTitle": "auto"}]) == "auto"
        assert session_title([]) is None
