# claude-code-session

Read a Claude Code session file (`~/.claude/projects/*/<session-id>.jsonl`): its
records, who wrote each one, and the tree they form.

A stub, cut 2026-12-31: it holds what `chatfs-cli` needs and nothing else. It
exists as a package so that a shared library could grow from it, e.g. with
`claude-code-archeology`. To keep that cheap it must never import `chatfs`.

- `records.py` -- parse; title, timestamps; which records a person wrote
- `tree.py` -- the conversation tree, with parallel tool calls put in line
