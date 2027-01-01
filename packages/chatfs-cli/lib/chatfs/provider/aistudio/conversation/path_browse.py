#!/usr/bin/env python3
"""Capture an AI Studio prompt by chat-dir address.

Usage:
    chatfs-provider-aistudio-conversation-path-browse <path-to-chat-dir-or-inside>

The argument resolves to a `.chat/$id/` directory (see
chatfs.shell.place.resolve_chat_dir; need not exist yet). Its
`.data/$id/meta.json` twin must already exist (placed by a prior url
browse).

Steps:
    1. browse $url → .data/$id/cdp.jsonl
    2. pluck cdp.jsonl → .data/$id/conversation.json.d/raw.json
    3. massage → .data/$id/conversation.json
    4. delegate to path_render
"""

import typed_json
from chatfs.layout import data_dir_of
from chatfs.parsing import parsing
from chatfs.provider.aistudio import layout as aistudio_layout
from chatfs.provider.aistudio.types import is_index_item
from chatfs.shell import sh as chatfs_sh
from chatfs.shell.capture import run_module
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
    url = aistudio_layout.url_for(meta["id"])

    data_dir = aistudio_layout.capture(url, chat_dir)
    raw = data_dir / "conversation.json.d" / "raw.json"
    run_module(
        "chatfs.provider.aistudio.conversation.massage_json",
        raw,
        data_dir / "conversation.json",
    )

    _ = chatfs_sh.run(
        [
            sys.executable,
            "-m",
            "chatfs.provider.aistudio.conversation.path_render",
            str(chat_dir),
        ],
    )


if __name__ == "__main__":
    main()
