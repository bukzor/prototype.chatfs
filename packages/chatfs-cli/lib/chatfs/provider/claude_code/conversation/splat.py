#!/usr/bin/env python3
"""Splat a Claude Code session into a `messages/` directory, one per record.

Usage:
    chatfs-provider-claude-code-conversation-splat <conversation.json> [output-dir]

Strictly one record, one message, whoever wrote it: `<stem>.json` is the
record verbatim, `<stem>.md` its rendered content. Prose is bare; everything
else (thinking, tool calls and results, injected context, Claude Code's own
notes) is a collapsed `<details type="...">`. A shape this doesn't know
renders as `<details type="unmodeled">` and warns on stderr.

Records without a `uuid` are bookkeeping, not messages. They stay in
conversation.json.
"""

import html
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import typed_json
from chatfs.layout import safe_filename
from chatfs.parsing import parsing
from chatfs.provider.claude_code.layout import Conversation, is_conversation, parse_time
from chatfs.shell import sh as chatfs_sh
from chatfs.splat import fenced_json, fenced_text, render_details
from chatfs.user_error import reports_user_errors
from claude_code_session.records import (
    HUMAN,
    content_blocks,
    holds_tool_result,
    is_message,
    object_field,
    origin_kind,
    text_field,
)
from typed_json import JsonObject, JsonValue

ENVELOPE = frozenset(
    {
        "cwd", "entrypoint", "gitBranch", "isSidechain", "logicalParentUuid",
        "parentUuid", "sessionId", "slug", "timestamp", "type", "userType",
        "uuid", "version",
    }
)  # fmt: skip
"""Fields nearly every record repeats; left out of a rendered raw record."""

LABEL_KEYS = (
    "description", "file_path", "command", "skill", "query", "pattern", "url",
    "to", "prompt",
)  # fmt: skip
"""Tool inputs that say what a call is about, best first."""

LABEL_LENGTH = 100

SHELL_COMMAND = re.compile(r"<bash-input>(.*)</bash-input>", re.DOTALL)
COMMAND_OUTPUT = re.compile(
    r"<(bash-stdout|bash-stderr|local-command-stdout|local-command-stderr)>.*",
    re.DOTALL,
)
SLASH_COMMAND = re.compile(r"<command-name>(.*?)</command-name>", re.DOTALL)
SLASH_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.DOTALL)


def warn_unmodeled(what: str) -> None:
    print(
        f"warning: unmodeled {what}, passed through -- extend {__file__}",
        file=sys.stderr,
    )


def label(text: str) -> str:
    """One short line, safe inside `<summary>`."""
    line = " ".join(text.split())
    if len(line) > LABEL_LENGTH:
        line = line[: LABEL_LENGTH - 1] + "…"
    return html.escape(line, quote=False)


def sender_of(record: JsonObject) -> str:
    """Who the reader should think wrote this. `user` means a person."""
    if record.get("type") == "assistant":
        return "assistant"
    if holds_tool_result(record):
        return "tool"
    kind = origin_kind(record)
    if kind is not None:
        return "user" if kind == HUMAN else kind
    if record.get("type") != "user":
        return "system"
    if record.get("isMeta") or record.get("isCompactSummary"):
        return "system"
    text = "".join(text_field(b, "text") or "" for b in content_blocks(record))
    return "system" if COMMAND_OUTPUT.fullmatch(text.strip()) else "user"


def render_prompt(text: str) -> str:
    """Typed text, with Claude Code's markup for `!` and `/` commands undone."""
    stripped = text.strip()
    if shell := SHELL_COMMAND.fullmatch(stripped):
        return fenced_text(f"! {shell[1]}")
    if COMMAND_OUTPUT.fullmatch(stripped):
        return render_details(
            "command_output", "🖥️", "Command output", fenced_text(stripped)
        )
    if stripped.startswith("<command-") and (name := SLASH_COMMAND.search(stripped)):
        args = SLASH_ARGS.search(stripped)
        return " ".join(part for part in (name[1], args[1] if args else "") if part)
    return stripped


def render_tool_use(block: JsonObject) -> str:
    name = text_field(block, "name") or "tool"
    tool_input = object_field(block, "input")
    about = next((v for k in LABEL_KEYS if (v := text_field(tool_input, k))), "")
    return render_details(
        "tool_call",
        "🛠️",
        label(f"{name} — {about}" if about else name),
        fenced_json(tool_input),
        tool=name,
    )


def render_result_item(item: JsonValue) -> str:
    match item:
        case str():
            return fenced_text(item)
        case {"type": "text", "text": str(text)}:
            return fenced_text(text)
        case {"type": "image"}:
            return "*[image]*"
        case {"type": "tool_reference", "tool_name": str(name)}:
            return f"- `{name}`"
        case _:
            return fenced_json(item)


def render_tool_result(block: JsonObject, tool_names: Mapping[str, str]) -> str:
    """Fenced, unlike prose: file contents and command output are full of
    lines that markdown would read as headings."""
    name = tool_names.get(text_field(block, "tool_use_id") or "", "tool")
    content = block.get("content")
    items: Sequence[JsonValue] = (
        content if isinstance(content, list) else [content or ""]
    )
    error = " — ERROR" if block.get("is_error") else ""
    return render_details(
        "tool_result",
        "📤",
        label(f"{name} — result{error}"),
        "\n\n".join(render_result_item(item) for item in items),
        tool=name,
    )


def render_block(block: JsonObject, tool_names: Mapping[str, str]) -> str:
    match block:
        case {"type": "text", "text": str(text)}:
            return text.strip()
        case {"type": "thinking", "thinking": str(thinking)}:
            # Often empty: the model's reasoning was withheld, or is only signed.
            body = thinking.strip() or "*(not recorded)*"
            return render_details("thinking", "💭", "Thinking", body)
        case {"type": "tool_use"}:
            return render_tool_use(block)
        case {"type": "tool_result"}:
            return render_tool_result(block, tool_names)
        case {"type": "image"}:
            return "*[image]*"
        case _:
            kind = text_field(block, "type") or "?"
            warn_unmodeled(f"content block type {kind!r}")
            return render_details(
                "unmodeled",
                "❓",
                label(f"Unrecognized content: {kind}"),
                fenced_json(block),
            )


def render_user(record: JsonObject, tool_names: Mapping[str, str]) -> str:
    blocks = content_blocks(record)
    if record.get("isMeta") or record.get("isCompactSummary"):
        kind, title = (
            ("compaction", "Compaction summary")
            if record.get("isCompactSummary")
            else ("injected", f"Injected: {origin_kind(record) or 'context'}")
        )
        body = "\n\n".join(render_block(block, tool_names) for block in blocks)
        return render_details(kind, "📎", label(title), body)
    return "\n\n".join(
        render_prompt(text) if (text := text_field(block, "text")) else rendered
        for block in blocks
        if (rendered := render_block(block, tool_names))
    )


def render_attachment(record: JsonObject) -> str:
    attachment = object_field(record, "attachment")
    kind = text_field(attachment, "type") or "?"
    if kind == "queued_command" and origin_kind(record) == HUMAN:
        prompt = attachment.get("prompt")
        blocks = content_blocks({"message": {"content": prompt}})
        return "\n\n".join(render_block(block, {}) for block in blocks)
    return render_details("attachment", "📎", label(kind), fenced_json(attachment))


def render_system(record: JsonObject) -> str:
    kind = text_field(record, "subtype") or "?"
    rest = {k: v for k, v in record.items() if k not in ENVELOPE}
    return render_details("system", "⚙️", label(kind), fenced_json(rest))


def render_record(record: JsonObject, tool_names: Mapping[str, str]) -> str:
    """The record's markdown. Never empty: every message is a turn."""
    match record.get("type"):
        case "assistant":
            pieces = [render_block(b, tool_names) for b in content_blocks(record)]
            body = "\n\n".join(piece for piece in pieces if piece)
        case "user":
            body = render_user(record, tool_names)
        case "attachment":
            body = render_attachment(record)
        case "system":
            body = render_system(record)
        case kind:
            warn_unmodeled(f"record type {kind!r}")
            body = render_details(
                "unmodeled",
                "❓",
                label(f"Unrecognized record: {kind}"),
                fenced_json(record),
            )
    return body or "*(empty)*"


def tool_names_in(records: Sequence[JsonObject]) -> dict[str, str]:
    """Call id -> tool name: a result names only the call it answers."""
    return {
        call_id: name
        for record in records
        if record.get("type") == "assistant"
        for block in content_blocks(record)
        if (call_id := text_field(block, "id")) and (name := text_field(block, "name"))
    }


def stem_for(record: JsonObject) -> str:
    """`<local time>.<sender>.<uuid>`, the message filename every provider uses."""
    when = parse_time(str(record["timestamp"])).astimezone()
    stamp = when.strftime(f"%Y-%m-%dT%H:%M:%S,{when.microsecond:06d}000%z")
    return safe_filename(f"{stamp}.{sender_of(record)}.{record['uuid']}")


def load_conversation(src: Path) -> Conversation:
    with parsing(src):
        document = typed_json.loads(src.read_text(encoding="utf-8"))
    assert is_conversation(document), src
    return document


def splat(src: Path, base_dir: Path) -> int:
    """Write every message of src into base_dir/messages/. Returns the count."""
    import shutil

    records = load_conversation(src)["records"]
    tool_names = tool_names_in(records)
    messages_dir = base_dir / "messages"
    if messages_dir.exists():
        shutil.rmtree(messages_dir)
    messages_dir.mkdir(parents=True)

    messages = [record for record in records if is_message(record)]
    for record in messages:
        stem = stem_for(record)
        _ = (messages_dir / f"{stem}.json").write_text(
            json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        _ = (messages_dir / f"{stem}.md").write_text(
            render_record(record, tool_names) + "\n", encoding="utf-8"
        )
    return len(messages)


@reports_user_errors
def main() -> None:
    if len(sys.argv) not in (2, 3):
        print(f"usage: {sys.argv[0]} <conversation.json> [output-dir]", file=sys.stderr)
        sys.exit(2)

    src = Path(sys.argv[1])
    base_dir = Path(sys.argv[2]) if len(sys.argv) == 3 else src.with_suffix(".splat")
    chatfs_sh.log(f"wrote {splat(src, base_dir)} message(s) to {base_dir}")


if __name__ == "__main__":
    main()
