# 2026-12-31 The claude-code provider: one record, one message

## Focus

Make "dump this Claude Code session into a project repo" a one-liner, using
the user's proof of concept as inspiration.

## What happened

`chatfs-provider-claude-code-conversation-file-browse` renders a session
file. Two things came first: `claude` became `claude-ai`, so neither name is
ambiguous, and two failing tests turned out to be a real bug. This machine's
libc is musl, without a `renameat2` wrapper, so every chat-dir swap had been
silently using the non-atomic fallback.

## Decisions

**Every record is a message; readability comes later.** The proof of concept
merged records into turns and left out thinking and tool results. The user
asked for 1:1 first: "make it work, then (after that) make it nice".

**A fork means a rewind.** 1:1 for messages can't mean 1:1 for links. Across
114 sessions, 7250 of 7417 raw forks are parallel tool calls, and following
them literally would label live results "superseded". A branch that contains
neither a new prompt nor a new reply is put back in line.

**Authorship is read, not guessed.** Claude Code records `origin.kind` on what
it is given. Only the output of `!` and `/` commands still needs its text
matched, because those records say nothing about themselves.

**`messages/*.json` like every other provider.** The case against was that tool
results can hold secrets. Credential-shaped strings turned up in 2 of about
8700 tool results: real, but no reason for one provider to differ. The how-to
says to read a chat dir before committing it.

**The format knowledge is its own package**, `claude-code-session`, which never
imports chatfs. `claude-code-archeology` was not used: it is unpublished and
needs a newer Python.

## Next session

Readability of `chat.md`, then sub-agents. Both are in
`packages/chatfs-cli/.claude/todo.md`.
