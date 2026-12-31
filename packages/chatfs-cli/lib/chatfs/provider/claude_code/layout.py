"""Provider adapter for Claude Code: local session files, no web host."""

from datetime import datetime
from typing import Final, TypedDict, TypeGuard

from typed_json import JsonObject, JsonValue

PROVIDER: Final = "claude-code"
"""This provider's path segment under a cache root (`chatfs.cli.extract_cache`)."""


class Meta(TypedDict):
    """meta.json. Claude Code keeps no index to copy an entry from, so every
    field is read off the session file; `source` is where to capture it again."""

    uuid: str
    title: str
    created_at: str
    updated_at: str
    source: str


class Conversation(TypedDict):
    """conversation.json: the session's records, verbatim and in file order."""

    uuid: str
    records: list[JsonObject]


def is_meta(value: JsonValue) -> TypeGuard[Meta]:
    return isinstance(value, dict) and all(
        isinstance(value.get(key), str) for key in Meta.__annotations__
    )


def is_conversation(value: JsonValue) -> TypeGuard[Conversation]:
    if not isinstance(value, dict) or not isinstance(value.get("uuid"), str):
        return False
    records = value.get("records")
    return isinstance(records, list) and all(isinstance(r, dict) for r in records)


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
