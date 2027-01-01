#!/usr/bin/env python3
"""Capture a chatgpt.com conversation by chat-dir address.

Usage:
    chatfs-provider-chatgpt-conversation-path-browse <path-to-chat-dir-or-inside>

The argument resolves to a `.chat/$UUID/` directory (see
chatfs.shell.place.resolve_chat_dir; need not exist yet). Its
`.data/$UUID/meta.json` twin must already exist (placed by index splat
or url browse).

Steps:
    1. browse $url → .data/$UUID/cdp.jsonl
    2. pluck cdp.jsonl → .data/$UUID/conversation.json.d/raw.jsonl
    3. assemble → .data/$UUID/conversation.json
    4. delegate to path_render
"""

import typed_json
from chatfs.layout import data_dir_of
from chatfs.parsing import parsing
from chatfs.provider.chatgpt import layout as chatgpt_layout
from chatfs.provider.chatgpt.types import is_index_item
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
    assert is_index_item(meta), meta
    url = chatgpt_layout.url_for(meta["id"])

    _ = chatgpt_layout.assemble_conversation(chatgpt_layout.capture(url, chat_dir))

    _ = chatfs_sh.run(
        [
            sys.executable,
            "-m",
            "chatfs.provider.chatgpt.conversation.path_render",
            str(chat_dir),
        ],
    )


if __name__ == "__main__":
    main()
