"""Rewinds fork the tree; parallel tool calls don't."""

from claude_code_session.tree import ROOT, session_tree
from typed_json import JsonObject


def prompt(uuid: str, parent: str | None) -> JsonObject:
    return {
        "type": "user",
        "uuid": uuid,
        "parentUuid": parent,
        "message": {"content": uuid},
    }


def reply(uuid: str, parent: str | None, message_id: str) -> JsonObject:
    return {
        "type": "assistant",
        "uuid": uuid,
        "parentUuid": parent,
        "message": {"id": message_id, "content": []},
    }


def result(uuid: str, parent: str | None) -> JsonObject:
    return {
        "type": "user",
        "uuid": uuid,
        "parentUuid": parent,
        "message": {"content": [{"type": "tool_result"}]},
    }


def line_from(children: dict[str, list[str]], node: str) -> list[str]:
    """Follow only-children down from `node`."""
    seen: list[str] = []
    while len(kids := children.get(node, [])) == 1:
        node = kids[0]
        seen.append(node)
    return seen


class DescribeSessionTree:
    def it_keeps_a_rewind_as_a_fork(self):
        tree = session_tree(
            [
                prompt("p1", None),
                reply("a1", "p1", "m1"),
                prompt("p2", "a1"),
                prompt("p2b", "a1"),
            ]
        )
        assert tree.children["a1"] == ["p2", "p2b"]

    def it_puts_parallel_tool_results_in_line(self):
        tree = session_tree(
            [
                prompt("p1", None),
                reply("call1", "p1", "m1"),
                reply("call2", "call1", "m1"),
                result("result1", "call1"),
                result("result2", "call2"),
                reply("a2", "result2", "m2"),
            ]
        )
        assert line_from(tree.children, ROOT) == [
            "p1", "call1", "result1", "call2", "result2", "a2",
        ]  # fmt: skip

    def it_continues_from_an_earlier_calls_result(self):
        tree = session_tree(
            [
                reply("call1", None, "m1"),
                reply("call2", "call1", "m1"),
                result("result2", "call2"),
                result("result1", "call1"),
                reply("a2", "result1", "m2"),
            ]
        )
        assert line_from(tree.children, ROOT) == [
            "call1", "call2", "result2", "result1", "a2",
        ]  # fmt: skip

    def it_keeps_a_retried_reply_as_a_fork(self):
        tree = session_tree(
            [prompt("p1", None), reply("a1", "p1", "m1"), reply("a2", "p1", "m2")]
        )
        assert tree.children["p1"] == ["a1", "a2"]

    def it_joins_a_compaction_to_the_conversation_it_summarized(self):
        boundary: JsonObject = {
            "type": "system",
            "uuid": "boundary",
            "parentUuid": None,
            "logicalParentUuid": "p1",
        }
        tree = session_tree([prompt("p1", None), boundary])
        assert tree.parent_of["boundary"] == "p1"

    def it_hangs_a_message_with_a_missing_parent_off_the_root(self):
        assert session_tree([prompt("p1", "gone")]).parent_of == {"p1": ROOT}
