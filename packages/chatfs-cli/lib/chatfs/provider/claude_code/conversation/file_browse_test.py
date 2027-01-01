"""The command end to end, on a small session: a rewind, a parallel tool
call, a companion directory, then the same session captured again."""

import json
import subprocess
import sys
from pathlib import Path

from typed_json import JsonObject

SID = "11111111-2222-3333-4444-555555555555"


def record(
    uuid: str, parent: str | None, second: int, **fields: object
) -> dict[str, object]:
    return {
        "uuid": uuid,
        "parentUuid": parent,
        "sessionId": SID,
        "timestamp": f"2026-12-29T12:00:{second:02d}.000Z",
        **fields,
    }


def user(
    uuid: str, parent: str | None, second: int, content: object
) -> dict[str, object]:
    return record(uuid, parent, second, type="user", message={"content": content})


def reply(
    uuid: str, parent: str, second: int, mid: str, block: JsonObject
) -> dict[str, object]:
    return record(
        uuid, parent, second, type="assistant", message={"id": mid, "content": [block]}
    )


def call(tool_id: str) -> JsonObject:
    return {
        "type": "tool_use",
        "id": tool_id,
        "name": "Bash",
        "input": {"command": "ls"},
    }


def result(tool_id: str) -> list[JsonObject]:
    return [
        {"type": "tool_result", "tool_use_id": tool_id, "content": f"out-{tool_id}"}
    ]


SESSION: list[dict[str, object]] = [
    {"type": "custom-title", "customTitle": "My session", "sessionId": SID},
    user("p1", None, 1, "do it"),
    reply("c1", "p1", 2, "m1", call("t1")),
    reply("c2", "c1", 3, "m1", call("t2")),
    user("r1", "c1", 4, result("t1")),
    user("r2", "c2", 5, result("t2")),
    reply("a1", "r2", 6, "m2", {"type": "text", "text": "done"}),
    user("p2", "a1", 7, "first try"),
    user("p2b", "a1", 8, "second try"),
]


def write_session(path: Path, records: list[dict[str, object]]) -> None:
    _ = path.write_text("".join(json.dumps(r) + "\n" for r in records))


def run(leaf: str, *args: object) -> subprocess.CompletedProcess[str]:
    module = f"chatfs.provider.claude_code.conversation.{leaf}"
    return subprocess.run(
        [sys.executable, "-m", module, *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
    )


class DescribeFileBrowse:
    def it_captures_renders_and_recaptures(self, tmp_path: Path):
        src = tmp_path / f"{SID}.jsonl"
        write_session(src, SESSION)
        (tmp_path / SID / "subagents").mkdir(parents=True)
        _ = (tmp_path / SID / "subagents/agent-1.jsonl").write_text("{}\n")

        done = run("file_browse", "--cache", tmp_path / "cache", src)
        assert (done.returncode, done.stderr) == (0, "")
        chat_md = Path(done.stdout.strip())
        assert chat_md.parent.name == "My session"

        headings = [
            line.split("](")[0].split(" · ")[:2]
            for line in chat_md.read_text().splitlines()
            if line.lstrip("> ").startswith("# [")
        ]
        assert headings == [
            ["# [000", "user"],
            ["# [001", "assistant"],
            ["# [002", "tool"],
            ["# [003", "assistant"],
            ["# [004", "tool"],
            ["# [005", "assistant"],
            ["> # [006", "user"],
            ["# [007", "user"],
        ]
        assert chat_md.read_text().count("replies:") == 1

        data = chat_md.parent / ".data"
        assert (data / "session.jsonl").read_bytes() == src.read_bytes()
        assert (data / "session.jsonl.d/subagents/agent-1.jsonl").is_file()
        messages = list((chat_md.parent / "messages").iterdir())
        assert sorted(p.suffix for p in messages) == [".json"] * 8 + [".md"] * 8

        write_session(src, [*SESSION, user("p3", "p2b", 9, "one more")])
        again = run("path_browse", chat_md.parent)
        assert (again.returncode, again.stderr) == (0, "")
        assert "one more" in chat_md.read_text()

    def it_refuses_a_sub_agents_transcript(self, tmp_path: Path):
        src = tmp_path / "agent-1.jsonl"
        write_session(src, [{**user("p1", None, 1, "go"), "isSidechain": True}])
        done = run("file_browse", "--cache", tmp_path / "cache", src)
        assert done.returncode == 1
        assert "sub-agent" in done.stderr
        assert not (tmp_path / "cache").exists()
