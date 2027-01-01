# noun=conversation, locator=file

A file holding the conversation as its provider wrote it. Only `claude-code` has
one: `~/.claude/projects/<project>/<session-id>.jsonl`.

Not `path`: that locator means a chat dir in a cache, and one verb quietly
taking both is what explicit locators exist to prevent.

A session id is not a locator of its own. The shell already turns one into a
file (`~/.claude/projects/*/<session-id>.jsonl`), and a layer that guesses the
kind of argument is worth having only once there are two kinds. ([!@bukzor]
2026-12-31)

`file browse` copies the file into `.data/$UUID/`, places it, and renders. The
verb stays `browse`, though no browser opens, so that
`chatfs-conversation-path-browse` means "capture again" for every provider.

There is no dispatching form: a file path carries no provider, and there is only
one to choose.
