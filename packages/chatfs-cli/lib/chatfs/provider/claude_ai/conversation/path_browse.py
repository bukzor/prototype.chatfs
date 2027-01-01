#!/usr/bin/env python3
"""Capture a claude.ai conversation by chat-dir address.

Usage:
    chatfs-provider-claude-ai-conversation-path-browse <path-to-chat-dir-or-inside>

The argument resolves to a `.chat/$UUID/` directory (see
chatfs.shell.place.resolve_chat_dir; need not exist yet). Its
`.data/$UUID/meta.json` twin must already exist (placed by index splat
or url browse).

Steps:
    1. browse $url → .data/$UUID/cdp.jsonl
    2. pluck cdp.jsonl → .data/$UUID/conversation.json
    3. delegate to path_render, as a subprocess (see path_render's own
       module docstring for why: the CLI-shaped calling convention stays
       exercised, and subsystem coupling stays scoped to argv/stdio)
"""

import typed_json
from chatfs.layout import data_dir_of
from chatfs.parsing import parsing
from chatfs.provider.claude_ai import layout as claude_ai_layout
from chatfs.provider.claude_ai.pluck import pluck_conversation
from chatfs.provider.claude_ai.types import is_index_item
from chatfs.shell import sh as chatfs_sh
from chatfs.shell.capture import capture
from chatfs.shell.place import resolve_chat_dir
from chatfs.user_error import reports_user_errors


@reports_user_errors
def main() -> None:
    import sys

    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <path-to-chat-dir-or-inside>", file=sys.stderr)
        sys.exit(2)

    chat_dir = resolve_chat_dir(sys.argv[1])
    meta_path = data_dir_of(chat_dir) / "meta.json"
    with parsing(meta_path):
        meta = typed_json.loads(meta_path.read_text())
    assert is_index_item(meta), meta
    url = claude_ai_layout.url_for(meta["uuid"])

    _ = capture(url, chat_dir, pluck_conversation)

    _ = chatfs_sh.run(
        [
            sys.executable,
            "-m",
            "chatfs.provider.claude_ai.conversation.path_render",
            str(chat_dir),
        ],
    )


if __name__ == "__main__":
    main()
