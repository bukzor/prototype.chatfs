#!/usr/bin/env python3
"""Splat claude-ai index pages into per-chat storage.

Reads pages on stdin (one `{data: [...], has_more}` object per line; the
output of `chatfs.provider.claude_ai.pluck.pluck_index_pages`). For each
item, calls place_meta which:

    - writes $root/.data/$UUID/meta.json
    - purges existing view symlinks for $UUID
    - creates a view dir-symlink under $root/YYYY/MM/DD/HH:MM:SS±HH:MM/

stdout: one placement record per chat placed (jsonl) --
`{id, title, chat_dir, view, updated}`, the shared shape every provider's index
splat emits. Deduplicated: a uuid already placed this run
is re-written but not re-announced, so the line count matches the
"placed N item(s)" summary. Feed it to whatever acts on a fresh
index -- `jq -r .chat_dir | xargs -rL1 chatfs-provider-claude-ai-conversation-path-browse`.

Pages overlap (the SPA re-fetches stable pages as the user scrolls), so
duplicate uuids across pages are expected; last-write-wins.
"""

import json

import typed_json
from chatfs.cli import extract_cache
from chatfs.provider.claude_ai import layout as claude_ai_layout
from chatfs.provider.claude_ai.types import is_index_page
from chatfs.shell import sh as chatfs_sh
from chatfs.shell.place import place_meta
from chatfs.user_error import reports_user_errors


@reports_user_errors
def main() -> None:
    import os
    import sys

    root, rest = extract_cache(sys.argv[1:], os.environ, claude_ai_layout.PROVIDER)
    if root is None or rest:
        print(f"usage: {sys.argv[0]} --cache <dir>", file=sys.stderr)
        sys.exit(2)

    root.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    dups = 0
    for line in sys.stdin:
        page = typed_json.loads(line)
        assert is_index_page(page), page
        for item in page["data"]:
            uuid = item["uuid"]
            if uuid in seen:
                dups += 1
            placed = place_meta(
                item["uuid"],
                item["name"],
                claude_ai_layout.created_at(item["created_at"]),
                item,
                root,
                updated=claude_ai_layout.updated_at(item),
            )
            if uuid not in seen:
                print(json.dumps(placed.record()))
            seen.add(uuid)
    chatfs_sh.log(
        f"placed {len(seen)} item(s) under {root} "
        + f"({dups} duplicate-uuid re-writes across pages)"
    )


if __name__ == "__main__":
    main()
