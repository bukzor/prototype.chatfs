"""Capture a session: copy it out of `~/.claude/projects`, then place it.

Real I/O. Produces, in `.data/$UUID/`:

    session.jsonl       the session file, byte for byte
    session.jsonl.d/    its companion directory, when it has one: sub-agent
                        transcripts and oversized tool results
    conversation.json   the same records as one document
    meta.json           identity, times, and where the session came from
"""

import json
import shutil
import sys
from pathlib import Path

from chatfs.layout import chat_dir_for, data_dir_for
from chatfs.provider.claude_code.layout import Conversation, Meta, parse_time
from chatfs.shell import locks as chatfs_locks
from chatfs.shell.atomic import staged
from chatfs.shell.place import place_meta
from chatfs.user_error import UserError
from claude_code_session.records import (
    message_times,
    parse_records,
    session_title,
    text_field,
)
from typed_json import JsonObject


def read_session(src: Path) -> list[JsonObject]:
    with src.open(encoding="utf-8") as lines:
        records, malformed = parse_records(lines)
    if malformed:
        print(
            f"warning: {src}: not JSON records, kept only in session.jsonl: "
            + f"line(s) {malformed}",
            file=sys.stderr,
        )
    return records


def session_id_of(src: Path, records: list[JsonObject]) -> str:
    """The id its records carry -- not the filename, which a copy can change.

    A sub-agent's transcript carries its parent's id, so capturing one would
    overwrite the parent's chat.
    """
    ids = {sid for r in records if (sid := text_field(r, "sessionId"))}
    if len(ids) != 1 or not message_times(records):
        raise UserError(f"{src}: not a Claude Code session file")
    if any(r.get("isSidechain") for r in records):
        raise UserError(f"{src}: a sub-agent's transcript; capture its session instead")
    return ids.pop()


def capture_session(src: Path, root: Path) -> Path:
    """Copy the session at `src` into the cache and place it. Returns its
    chat dir, which doesn't exist until the first render."""
    if not src.is_file():
        raise UserError(f"{src}: no such session file")
    uuid = session_id_of(src, read_session(src))
    data_dir = data_dir_for(uuid, root)
    data_dir.mkdir(parents=True, exist_ok=True)

    with chatfs_locks.write_locked(data_dir):
        with staged(data_dir / "session.jsonl", anchor=data_dir) as tmp:
            _ = shutil.copyfile(src, tmp)
        companions = src.with_suffix("")
        if companions.is_dir():
            with staged(data_dir / "session.jsonl.d", anchor=data_dir) as tmp:
                _ = shutil.copytree(companions, tmp)

        # From the copy: the original may be growing as we read it.
        records = read_session(data_dir / "session.jsonl")
        with staged(data_dir / "conversation.json", anchor=data_dir) as tmp:
            document = Conversation(uuid=uuid, records=records)
            _ = tmp.write_text(
                json.dumps(document, indent=2, ensure_ascii=False) + "\n"
            )

        times = message_times(records)
        meta = Meta(
            uuid=uuid,
            title=session_title(records) or "",
            created_at=times[0],
            updated_at=times[-1],
            source=str(src),
        )
        _ = place_meta(
            uuid,
            meta["title"],
            parse_time(times[0]),
            meta,
            root,
            updated=parse_time(times[-1]),
        )
    return chat_dir_for(uuid, root)
