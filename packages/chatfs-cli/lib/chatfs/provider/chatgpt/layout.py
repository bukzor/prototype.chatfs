"""Provider adapter for the chatgpt mockup — pure chatgpt-shaped knowledge:
URL <-> uuid conversion and create_time parsing. See chatfs.layout for the
shared storage/view-tree vocabulary and chatfs.shell.{capture,place} for the
side-effecting operations built on it.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Final
from urllib.parse import urlparse

from chatfs.provider.chatgpt.pluck import pluck_conversation
from chatfs.provider.chatgpt.types import IndexItem
from chatfs.shell import sh as chatfs_sh
from chatfs.shell.atomic import staged
from chatfs.shell.capture import capture as _capture
from chatfs.shell.capture import run_module
from chatfs.shell.place import Placement
from chatfs.shell.place import place_meta as _place_meta

HOST: Final = "chatgpt.com"
"""The web host this provider serves conversations from -- the half of a
URL that identifies which provider a link belongs to."""

PROVIDER: Final = "chatgpt"
"""This provider's path segment under a cache root (`chatfs.cli.extract_cache`)."""


def url_for(uuid: str) -> str:
    return f"https://{HOST}/c/{uuid}"


def uuid_from_url(url: str) -> str:
    parts = urlparse(url).path.strip("/").split("/")
    assert len(parts) == 2 and parts[0] == "c", url
    return parts[1]


def created_at(create_time: str | float) -> datetime:
    """Parse chatgpt's create_time — both shapes it returns.

    - str: index endpoint, e.g. '2026-04-15T14:53:42.270850Z'
    - float: conversation document, Unix seconds
    """
    if isinstance(create_time, (int, float)):
        return datetime.fromtimestamp(create_time, tz=timezone.utc)
    else:
        return datetime.fromisoformat(create_time.replace("Z", "+00:00"))


def updated_at(item: IndexItem) -> datetime | None:
    """When chatgpt last changed this conversation, per its index.

    None when the item omits `update_time` -- an answer of "can't judge
    this one", never a crash, since the field isn't guaranteed by the
    type guards that gate the splat.
    """
    value = item.get("update_time")
    return created_at(value) if value is not None else None


def capture(url: str, chat_dir: Path) -> Path:
    """Browse $url and pluck the conversation-bearing responses -- assembly
    into `conversation.json` is a separate stage.

    `conversation.json.d/raw.jsonl`, not `conversation.json`: chatgpt may
    answer with one whole document or with a chain of pages, and only
    `chatfs.provider.chatgpt.conversation.assemble` knows which it got, so
    the pluck output is scratch under the eventual contract file's `.d/`
    sibling (`path-ownership.md`) rather than a second contract name.
    """
    return _capture(
        url,
        chat_dir,
        pluck_conversation,
        conversation_filename="conversation.json.d/raw.jsonl",
    )


def assemble_conversation(data_dir: Path) -> Path:
    """Build `conversation.json` from the plucked responses; return its path.

    Staged, so the capture that reaches this stage incomplete -- chatgpt
    paginates, and a reader who didn't scroll to the top leaves a page
    unfetched -- raises without destroying the last whole document.
    """
    raw = data_dir / "conversation.json.d" / "raw.jsonl"
    conversation = data_dir / "conversation.json"
    chatfs_sh.log(f"Assembling {raw} → {conversation} ...")
    with staged(conversation, anchor=data_dir) as tmp:
        run_module("chatfs.provider.chatgpt.conversation.assemble", raw, tmp)
    return conversation


def place_meta(item: IndexItem, root: Path) -> Placement:
    """Write meta.json into `.data/$UUID/`, refresh the view dir-symlink.

    Returns the placement -- see chatfs.shell.place.Placement.
    """
    return _place_meta(
        item["id"],
        item["title"],
        created_at(item["create_time"]),
        item,
        root,
        updated=updated_at(item),
    )
