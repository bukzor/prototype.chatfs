#!/usr/bin/env python3
"""Render a claude-ai conversation by URL, using already-captured artifacts.

Usage:
    chatfs-provider-claude-ai-conversation-url-render --cache <dir> <claude-url>

Resolves the conversation UUID from the URL and delegates to path_render
against `.chat/$UUID/`, as a subprocess (see path_render's own module
docstring for why).
"""
from chatfs.cli import extract_cache
from chatfs.layout import chat_dir_for, data_dir_for
from chatfs.provider.claude_ai import layout as claude_ai_layout
from chatfs.shell import sh as chatfs_sh
from chatfs.user_error import reports_user_errors


@reports_user_errors
def main() -> None:
    import os
    import sys

    root, rest = extract_cache(sys.argv[1:], os.environ, claude_ai_layout.PROVIDER)
    if root is None or len(rest) != 1:
        print(f"usage: {sys.argv[0]} --cache <dir> <claude-url>", file=sys.stderr)
        sys.exit(2)
    (url,) = rest

    uuid = claude_ai_layout.uuid_from_url(url)
    chat_dir = chat_dir_for(uuid, root)
    assert (data_dir_for(uuid, root) / "meta.json").exists(), (
        f"chat not yet placed: {chat_dir} (run index browse first)"
    )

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
