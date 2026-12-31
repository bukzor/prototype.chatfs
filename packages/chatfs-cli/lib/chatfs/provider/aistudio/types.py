"""Shared types for the AI Studio mockup.

Unlike chatgpt and claude-ai, AI Studio's source is JSPB (positional
arrays, not keyed objects), so there is no native conversation-item
dict to pass through. `IndexItem` is therefore *synthesized* from
positional fields — the keys are ours, not the service's (see
`chatfs.provider.aistudio.layout.index_item`).

The synthesized shape echoes the chatgpt one (id/title/create_time) —
the outlier is claude-ai (uuid/name/created_at, ISO string). But the echo
isn't free: AI Studio's created field arrives as a numeric *string*,
coerced to int here, where chatgpt's is already numeric. That two of
three providers nearly share this shape is the load-bearing signal for
the shared-layout boundary.
"""

from typing import NotRequired, TypedDict, TypeGuard

from typed_json import JsonValue


class IndexItem(TypedDict):
    """A conversation's identity fields, synthesized from the JSPB doc.

    Only the fields layout reads are declared. Written verbatim to
    meta.json — but synthesized, not a verbatim service payload, since
    JSPB has no keyed object to pass through.

    `create_time` is NotRequired: it's only known once the first
    chunk's true createTime has actually been fetched (a full
    ResolveDriveResource capture). A ListPrompts index entry carries no
    turn content, so it can't supply one — `last_modified` (which every
    entry does carry) is NOT a substitute for it here: per
    design.kb/040-design.kb/no-partial-synthesis.md, we don't write an
    approximate value into a field named for something more precise.
    See chatfs.provider.aistudio.layout.index_item/place_meta for how
    the two provenances are told apart and how the view tree reflects
    the difference.
    """

    id: str  # Drive prompt id, `prompts/` prefix stripped
    title: str
    last_modified: (
        int  # unix seconds, metadata.lastModified.revisionTime — always known
    )
    create_time: NotRequired[
        int
    ]  # unix seconds, first chunk's createTime — only known once fetched


class Turn(TypedDict):
    """One entry in `prompt.chunkedPrompt.chunks[]`.

    Only the fields splat/layout read are declared; pass-through fields
    (grounding, tokenCount, thinkingLevel, …) ride along in the .json
    output untyped.
    """

    role: str  # "user" | "model"
    text: str
    # NotRequired: era-dependent, not corrupt -- older captures' chunks
    # simply don't carry it (observed: all-or-nothing per conversation so
    # far, but handled per-turn since that isn't guaranteed for every
    # capture). See conversation/render.py's `_time`.
    createTime: NotRequired[tuple[str, int]]  # [seconds-string, nanos] pair
    isThought: NotRequired[int]  # 1 when present; absent otherwise
    finishReason: NotRequired[int]  # 1 == STOP, present on completed model turns


class LastModified(TypedDict):
    revisionTime: tuple[
        str, int
    ]  # [seconds-string, nanos] pair — same shape as Turn.createTime


class Metadata(TypedDict):
    displayName: str
    lastModified: LastModified


class ChunkedPrompt(TypedDict):
    # NotRequired: present-but-empty ({}) on a ListPrompts index entry —
    # the index carries no turn content, only identity/metadata. See
    # IndexItem's create_time.
    chunks: NotRequired[list[Turn]]


class Prompt(TypedDict):
    name: str  # "prompts/<id>"
    metadata: Metadata
    chunkedPrompt: ChunkedPrompt


class Conversation(TypedDict):
    """The massaged conversation.json payload — chatfs.provider.aistudio.conversation.massage_json's output."""

    prompt: Prompt


def is_index_item(value: JsonValue) -> TypeGuard[IndexItem]:
    return (
        isinstance(value, dict)
        and isinstance(value.get("id"), str)
        and isinstance(value.get("title"), str)
        and isinstance(value.get("last_modified"), int)
    )


def is_turn(value: JsonValue) -> TypeGuard[Turn]:
    return (
        isinstance(value, dict)
        and isinstance(value.get("role"), str)
        and isinstance(value.get("text"), str)
    )


def is_conversation(value: JsonValue) -> TypeGuard[Conversation]:
    if not isinstance(value, dict):
        return False
    prompt = value.get("prompt")
    if not isinstance(prompt, dict) or not isinstance(prompt.get("name"), str):
        return False
    metadata = prompt.get("metadata")
    chunked_prompt = prompt.get("chunkedPrompt")
    if not isinstance(metadata, dict) or not isinstance(chunked_prompt, dict):
        return False
    if not isinstance(metadata.get("displayName"), str):
        return False
    # NotRequired: absent (or present-but-empty) on a ListPrompts index
    # entry — no turn content. `.get("chunks", [])` accepts that, matching
    # ChunkedPrompt's declared shape (see IndexItem.create_time).
    chunks = chunked_prompt.get("chunks", [])
    return isinstance(chunks, list) and all(is_turn(c) for c in chunks)
