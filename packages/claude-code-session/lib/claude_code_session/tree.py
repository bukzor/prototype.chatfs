"""The conversation as a tree in which every fork is a rewind.

Raw parent links fork constantly: parallel tool calls each hang their result
off their own call, beside the next call. Across 114 real sessions
(2026-12-31), 7250 of 7417 raw forks were that and only 167 were rewinds. A
reader told "this reply was superseded" 7250 times over learns nothing true,
so those side branches are put back in line.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from claude_code_session.records import (
    is_message,
    is_prompt,
    object_field,
    text_field,
)
from typed_json import JsonObject

ROOT = "root"
"""Virtual parent of every message that names none."""


@dataclass(frozen=True)
class SessionTree:
    parent_of: dict[str, str]
    children: dict[str, list[str]]


def raw_parent(record: JsonObject) -> str | None:
    """A compaction's first record has no `parentUuid`; it names the
    conversation it summarized in `logicalParentUuid`."""
    return text_field(record, "parentUuid") or text_field(record, "logicalParentUuid")


def api_message_id(record: JsonObject) -> str | None:
    """One reply from the model is stored as one record per content block, all
    sharing this id."""
    if record.get("type") != "assistant":
        return None
    return text_field(object_field(record, "message"), "id")


def descendants(start: str, children: Mapping[str, list[str]]) -> Iterable[str]:
    """`start` and everything below it."""
    pending = [start]
    while pending:
        node = pending.pop()
        yield node
        pending.extend(children.get(node, []))


def carries_on(record: JsonObject, fork_message_id: str | None) -> bool:
    """Whether this record moves the conversation past the fork: a new prompt,
    or a reply other than the one that forked."""
    if record.get("type") == "assistant":
        return fork_message_id is None or api_message_id(record) != fork_message_id
    return is_prompt(record)


def session_tree(records: Iterable[JsonObject]) -> SessionTree:
    """Every message, once. At each fork, the branches that never carry the
    conversation on are chained, in file order, ahead of those that do."""
    messages = {str(r["uuid"]): r for r in records if is_message(r)}
    line = {uuid: n for n, uuid in enumerate(messages)}
    children: dict[str, list[str]] = {ROOT: []}
    for uuid, record in messages.items():
        parent = raw_parent(record)
        key = parent if parent is not None and parent in messages else ROOT
        children.setdefault(key, []).append(uuid)

    for fork in [ROOT, *messages]:
        branches = children.get(fork, [])
        if len(branches) < 2:
            continue
        fork_id = api_message_id(messages[fork]) if fork in messages else None
        live = [
            branch
            for branch in branches
            if any(
                carries_on(messages[n], fork_id) for n in descendants(branch, children)
            )
        ]
        aside = sorted(
            (n for b in branches if b not in live for n in descendants(b, children)),
            key=line.__getitem__,
        )
        for above, node in zip([fork, *aside], aside):
            children[above] = [node]
        if aside:
            children[aside[-1]] = live

    parent_of = {kid: parent for parent, kids in children.items() for kid in kids}
    return SessionTree(parent_of, children)
