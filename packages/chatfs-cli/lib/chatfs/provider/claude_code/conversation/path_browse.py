#!/usr/bin/env python3
"""Capture a Claude Code session again, by chat-dir address.

Usage:
    chatfs-provider-claude-code-conversation-path-browse <path-to-chat-dir-or-inside>

Re-reads the session file that meta.json names as its `source`.
"""

from pathlib import Path

import typed_json

from chatfs.layout import data_dir_of
from chatfs.parsing import parsing
from chatfs.provider.claude_code.capture import capture_session
from chatfs.provider.claude_code.layout import is_meta
from chatfs.shell import sh as chatfs_sh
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
    assert is_meta(meta), meta

    captured = capture_session(Path(meta["source"]), chat_dir.parent.parent)
    assert captured == chat_dir, (captured, chat_dir)
    _ = chatfs_sh.run(
        [
            sys.executable,
            "-m",
            "chatfs.provider.claude_code.conversation.path_render",
            chat_dir,
        ]
    )


if __name__ == "__main__":
    main()
