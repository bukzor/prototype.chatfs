"""One session record at a time: parsing, and what a record says about itself.

A session file is JSONL. Records that carry a `uuid` are the conversation;
the rest are Claude Code's own bookkeeping (titles, modes, file snapshots).
"""

import json
from collections.abc import Iterable, Sequence

import typed_json
from typed_json import JsonObject

HUMAN = "human"
"""The `origin.kind` of a prompt a person wrote."""


def parse_records(lines: Iterable[str]) -> tuple[list[JsonObject], list[int]]:
    """Every record, plus the 1-based numbers of lines that aren't one.

    A session still being written, or one a crash cut short, can end in half
    a line. The caller decides how loudly to say so.
    """
    records: list[JsonObject] = []
    malformed: list[int] = []
    for number, line in enumerate(lines, start=1):
        try:
            record = typed_json.loads(line)
        except json.JSONDecodeError:
            malformed.append(number)
            continue
        if typed_json.is_json_object(record):
            records.append(record)
        else:
            malformed.append(number)
    return records, malformed


def text_field(record: JsonObject, key: str) -> str | None:
    value = record.get(key)
    return value if isinstance(value, str) else None


def object_field(record: JsonObject, key: str) -> JsonObject:
    """The object at `key`; empty when absent or some other type."""
    value = record.get(key)
    return value if isinstance(value, dict) else {}


def is_message(record: JsonObject) -> bool:
    """Whether this record is part of the conversation tree."""
    return text_field(record, "uuid") is not None


def content_blocks(record: JsonObject) -> list[JsonObject]:
    """The message's content, with the plain-string form as one text block."""
    content = object_field(record, "message").get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if isinstance(content, list):
        return [block for block in content if isinstance(block, dict)]
    return []


def holds_tool_result(record: JsonObject) -> bool:
    return any(block.get("type") == "tool_result" for block in content_blocks(record))


def origin_kind(record: JsonObject) -> str | None:
    """Who this text came from, in Claude Code's own words: `human`, `peer`,
    `task-notification`, ... A prompt typed while Claude was working is an
    attachment, and says so one level down."""
    queued = object_field(record, "attachment")
    return text_field(object_field(record, "origin"), "kind") or text_field(
        object_field(queued, "origin"), "kind"
    )


def is_prompt(record: JsonObject) -> bool:
    """Whether this `user` record opens an exchange: neither a tool result
    nor text Claude Code injected."""
    return (
        record.get("type") == "user"
        and not record.get("isMeta")
        and not record.get("isCompactSummary")
        and not holds_tool_result(record)
    )


def session_title(records: Sequence[JsonObject]) -> str | None:
    """The newest title: the user's own if they set one, else the generated one."""
    for key in ("customTitle", "aiTitle"):
        titles = [title for r in records if (title := text_field(r, key))]
        if titles:
            return titles[-1]
    return None


def message_times(records: Iterable[JsonObject]) -> list[str]:
    """Each message's ISO 8601 UTC timestamp, sorted."""
    return sorted(
        time for r in records if is_message(r) and (time := text_field(r, "timestamp"))
    )
