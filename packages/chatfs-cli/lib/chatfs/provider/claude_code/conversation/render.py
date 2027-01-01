#!/usr/bin/env python3
"""Render a splatted Claude Code session to markdown on stdout.

Usage:
    chatfs-provider-claude-code-conversation-render <path-to-chat-dir-or-inside>

One turn per message. What a fork means, and why parallel tool calls aren't
one, is `claude_code_session.tree`'s; the notation is `chatfs.render`'s.

Reads conversation.json through `chat_dir/.data`, which resolves in a staged
scratch dir as well as in the final one.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

from chatfs.layout import DATA_DIR_NAME
from chatfs.provider.claude_code.conversation.splat import (
    load_conversation,
    sender_of,
    stem_for,
)
from chatfs.provider.claude_code.layout import parse_time
from chatfs.render import ConversationTree, Turn, render_tree
from chatfs.shell import sh as chatfs_sh
from chatfs.shell.place import resolve_chat_dir
from chatfs.user_error import reports_user_errors
from claude_code_session.records import is_message
from claude_code_session.tree import ROOT, session_tree
from typed_json import JsonObject


def turn_for(record: JsonObject, body: str) -> Turn:
    """The heading's time is to the minute; the link carries the rest."""
    stem = stem_for(record)
    return Turn(sender_of(record), stem[:16], f"messages/{stem}.md", body)


def render_session(
    records: Sequence[JsonObject], bodies: Mapping[str, str]
) -> tuple[str, int]:
    """Markdown and turn count. `bodies` is keyed by message uuid.

    The live end is the newest message, which is where `--resume` picks up.
    """
    messages = {str(r["uuid"]): r for r in records if is_message(r)}
    links = session_tree(records)
    tree = ConversationTree(
        root=ROOT,
        parent_of=links.parent_of,
        children=links.children,
        created={
            uuid: parse_time(str(r["timestamp"])).timestamp()
            for uuid, r in messages.items()
        },
        current=list(messages)[-1],
    )
    return render_tree(
        tree, {uuid: turn_for(r, bodies[uuid]) for uuid, r in messages.items()}
    )


def render_chat_dir(chat_dir: Path) -> tuple[str, int]:
    records = load_conversation(chat_dir / DATA_DIR_NAME / "conversation.json")[
        "records"
    ]
    bodies = {
        str(r["uuid"]): (chat_dir / "messages" / f"{stem_for(r)}.md")
        .read_text(encoding="utf-8")
        .rstrip()
        for r in records
        if is_message(r)
    }
    return render_session(records, bodies)


@reports_user_errors
def main() -> None:
    import sys

    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <path-to-chat-dir-or-inside>", file=sys.stderr)
        sys.exit(2)

    markdown, count = render_chat_dir(resolve_chat_dir(sys.argv[1]))
    _ = sys.stdout.write(markdown)
    chatfs_sh.log(f"Rendered {count} turn(s).")


if __name__ == "__main__":
    main()
