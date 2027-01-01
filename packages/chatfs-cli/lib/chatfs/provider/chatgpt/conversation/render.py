#!/usr/bin/env python3
"""Render a chatgpt conversation to readable markdown on stdout.

The fork-fact notation -- what the output guarantees a reader, including
excerpt readers -- is specified and implemented in `chatfs.render`; this
module contributes only the chatgpt-shaped parts: message-file stems
(4-part, with content_type), the `mapping`/`current_node` tree encoding,
and the repair of chatgpt's legitimately turn-less nodes (system
placeholders, empty thought summaries) via `normalize_turnless` -- a
turn-less fork gets a synthetic heading linking its `.json` record, so
fork facts always have an anchor.

Usage:
    chatfs-provider-chatgpt-conversation-render <path-to-chat-dir-or-inside>

Reads `conversation.json` via `chat_dir/.data` (the inspection symlink
to `.data/$UUID/`), not by computing that path directly -- path_render
invokes this leaf against a staged scratch sibling whose own name
isn't the bare uuid, so the symlink (already placed by path_render
before this runs, with the correct uuid) is the only path shape valid
in both that context and the final, promoted chat_dir.

stdout: rendered markdown.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

import typed_json
from chatfs.layout import DATA_DIR_NAME
from chatfs.parsing import parsing
from chatfs.provider.chatgpt.types import Conversation, is_conversation
from chatfs.render import ConversationTree, Turn, normalize_turnless, render_tree
from chatfs.shell import sh as chatfs_sh
from chatfs.shell.place import resolve_chat_dir
from chatfs.user_error import reports_user_errors

VIRTUAL_ROOT = ""
"""Stands in for chatgpt's `parent: null`: the virtual root must be an id
that is named as a parent but is never a node."""


class Stem(NamedTuple):
    """A parsed message-file basename: <iso-ts>.<role>.<uuid>.<content_type>."""

    stem: str
    ts: str
    role: str
    content_type: str

    def note(self) -> str:
        """The heading qualifier: the content type, except `text` (the norm)."""
        return (
            "" if self.content_type == "text" else self.content_type.replace("_", " ")
        )


def load_stems(messages_dir: Path) -> dict[str, Stem]:
    """uuid → its parsed stem, for every splatted message record."""
    stems: dict[str, Stem] = {}
    for entry in messages_dir.iterdir():
        if entry.suffix != ".json":
            continue
        parts = entry.stem.split(".")  # iso-ts has no '.'
        if len(parts) == 4:
            ts, role, uuid, content_type = parts
            stems[uuid] = Stem(entry.stem, ts, role, content_type)
    return stems


def load_turns(messages_dir: Path, stems: dict[str, Stem]) -> dict[str, Turn]:
    """uuid → its Turn, for every message that rendered to a body. Headings
    show date-to-the-minute wall-clock time (matching the claude-ai renderer);
    the full timestamp survives in the link."""
    turns: dict[str, Turn] = {}
    for uuid, s in stems.items():
        md_path = messages_dir / f"{s.stem}.md"
        if md_path.exists():
            turns[uuid] = Turn(
                s.role,
                s.ts[:16],
                f"messages/{s.stem}.md",
                md_path.read_text().rstrip(),
                s.note(),
            )
    return turns


def build_tree(conversation: Conversation) -> ConversationTree:
    """Reshape `mapping` into the shared tree, cross-checking that its
    parent pointers and children arrays agree.

    `metadata.has_versions` becomes `uncaptured_versions`: on the
    paginated endpoints the mapping is a chain, so a flagged node's
    siblings are nowhere in the document and the flag is all that says
    they existed."""
    mapping = conversation["mapping"]
    children: dict[str, list[str]] = {VIRTUAL_ROOT: []}
    created: dict[str, float] = {}
    uncaptured: set[str] = set()
    for nid, node in mapping.items():
        kids = list(node.get("children") or [])
        for c in kids:
            assert mapping[c].get("parent") == nid, (c, nid)
        children[nid] = kids
        if node.get("parent") is None:
            children[VIRTUAL_ROOT].append(nid)
        message = node.get("message")
        created[nid] = (message.get("create_time") or 0.0) if message else 0.0
        if message and message.get("metadata", {}).get("has_versions"):
            uncaptured.add(nid)
    return ConversationTree(
        root=VIRTUAL_ROOT,
        parent_of={
            nid: node.get("parent") or VIRTUAL_ROOT for nid, node in mapping.items()
        },
        children=children,
        created=created,
        current=conversation["current_node"],
        uncaptured_versions=uncaptured,
    )


def make_turn(nid: str, stems: Mapping[str, Stem]) -> Turn:
    """A turn-less fork's anchor: heading only, linking the .json record."""
    s = stems[nid]
    return Turn(s.role, s.ts[:16], f"messages/{s.stem}.json", "", s.note())


def render_conversation(
    conversation: Conversation,
    stems: Mapping[str, Stem],
    turns: Mapping[str, Turn],
) -> tuple[str, int]:
    """The pure render pipeline: conversation mapping + stems + loaded turns →
    the full markdown document. Returns (markdown, turn count)."""
    tree, turns = normalize_turnless(
        build_tree(conversation), turns, lambda nid: make_turn(nid, stems)
    )
    return render_tree(tree, turns)


@reports_user_errors
def main() -> None:
    import sys

    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <path-to-chat-dir-or-inside>", file=sys.stderr)
        sys.exit(2)

    chat_dir = resolve_chat_dir(sys.argv[1])
    conversation_path = chat_dir / DATA_DIR_NAME / "conversation.json"
    with parsing(conversation_path):
        parsed = typed_json.loads(conversation_path.read_text())
    assert is_conversation(parsed), parsed
    conversation: Conversation = parsed
    messages_dir = chat_dir / "messages"

    stems = load_stems(messages_dir)
    # Every mapping node must have survived the messages_dir round trip -- a
    # missing entry would mean the stem-parsing above silently dropped a
    # message (e.g. a future field containing '.'), which would then vanish
    # from the tree instead of tripping a real splat/render bug. (Unlike
    # claude-ai's tree, most chatgpt nodes are legitimately bodiless -- system
    # placeholders, empty thought summaries -- so this checks .json coverage,
    # not .md coverage; `extract_text_content` raising on an unknown
    # content_type is what guards the .md side, at splat time.)
    assert set(stems) == set(conversation["mapping"]), set(
        conversation["mapping"]
    ) ^ set(stems)

    turns = load_turns(messages_dir, stems)
    markdown, count = render_conversation(conversation, stems, turns)
    _ = sys.stdout.write(markdown)

    chatfs_sh.log(f"Rendered {count} turn(s).")


if __name__ == "__main__":
    main()
