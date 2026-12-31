#!/usr/bin/env python3
"""Capture and render a Claude Code session, given its session file.

Usage:
    chatfs-provider-claude-code-conversation-file-browse --cache <dir> <session.jsonl>

Sessions live at `~/.claude/projects/<project>/<session-id>.jsonl`. Knowing
only the id, let the shell find it: `~/.claude/projects/*/<session-id>.jsonl`.

stdout: the path of the rendered chat.md.
"""

from pathlib import Path

from chatfs.cli import extract_cache
from chatfs.provider.claude_code.capture import capture_session
from chatfs.provider.claude_code.layout import PROVIDER
from chatfs.shell import sh as chatfs_sh
from chatfs.user_error import reports_user_errors


@reports_user_errors
def main() -> None:
    import os
    import sys

    root, rest = extract_cache(sys.argv[1:], os.environ, PROVIDER)
    if root is None or len(rest) != 1:
        print(f"usage: {sys.argv[0]} --cache <dir> <session.jsonl>", file=sys.stderr)
        sys.exit(2)

    chat_dir = capture_session(Path(rest[0]).resolve(), root)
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
