---
managed-by: Skill(llm-subtask)
cost-benefit-sweh:
  timebox:
    '@value': 4
    confidence: tentative
    rationale: |
      Third provider; local-files datasource (no BB1). Design open questions: locator shape, per-turn richness for tool calls/sub-agents/hooks, provider naming. Implementation after design: extractor reading ~/.claude/, locator parser, noun-verb extension. ~3-5 SWEh once unblocked.
  benefit-2w:
    '@value': 1
    confidence: tentative
    rationale: |
      Third provider unlocks rule-of-three signal for the shared-code refactor (sibling todo). Within 2w mostly design clarity not landing — claude.ai parity is the trigger and not yet done.
  cost-of-delay-2w:
    '@value': 0.1
    confidence: tentative
    rationale: |
      Gated on claude.ai parity. Each 2w of delay defers the rule-of-three test; small option value on earlier shared-lib design clarity.
---

# claude-code as next provider (datasource `~/.claude`)

**Priority:** Low (sequenced after the claude.ai parity ladder)
**Complexity:** Low–Medium structurally — no BB1 (no browser capture);
local-files datasource. Risk concentrates in modeling claude-code's
richer per-turn structure (tool calls, sub-agents, hooks).

**Context:**
- User note (2026-05-11): *"after claude.ai we add support for
  (localhost) claude-code, where the datasource is rather `~/.claude`,
  but the resulting chatfs is very similar."*
- `docs/dev/design.kb/040-design.kb/black-box-decomposition.md` — BB1 is
  optional for this provider (filesystem read replaces browser
  capture).
- `packages/chatfs-cli/design.kb/040-design.kb/cli-command-shape.kb/`
  — noun-verb command shape must extend to a non-URL locator.

## Scope

Add a third provider whose extractor reads `~/.claude/` directly.
Rendered chatfs view (chat-as-directory, `messages/<stem>.md`,
`chat.md`, `.data/`) stays the same shape as chatgpt and claude.ai.

## Open Questions

- **Locator:** project + session-id, absolute session-file path, or
  both?
- **Per-turn richness:** tool calls, sub-agent invocations, hook
  output — do they fit `messages/<stem>.md` cleanly, or does
  claude-code want a richer view?
- **Provider name:** `claudecode` collides visually with `claudeai`.
  Decide before scripts are named.
- **Sequence:** strictly after claude.ai, or could it leapfrog?
  (claude-code has no auth dance, no browser — fastest path to a
  second working provider, at the cost of less BB1 reuse signal.)

## Notes

Implementation deferred — scope and design pending claude.ai parity
landing (which crystallizes the noun-verb extension points).

> [!@bukzor] 2026-12-29, fb812e15: "take your proof of concept and close
> our chatfs todo, using it as "inspiration"." This lifts the deferral.

## Handoff (2026-12-29)

This file is the brief for one interactive session, which is its sole
writer from here on.

**Who wants it:** the user asked for a dump of a Claude Code session's
turns into a project repo, to keep beside the design that session produced,
and found no tool for it. The result should make that a one-liner for any
session.

**Proof of concept — inspiration, not a base to patch:**
`~/claude/soft-formalization/transcripts/claude-code-to-chatfs.py`, with its
output beside it in `b134421a-abf7-4d95-9b9a-b44022e5f2ef/`. Read both. It
is untracked in another repo; copy what you want, leave it in place.

What it showed:

- `chatfs.render.render_tree` needs nothing new: a session maps onto
  `ConversationTree` + `Turn`, and rewinds render as the fork asides.
- The modeling work is coalescing records into turns. Its rule (docstring)
  held on one 999-record session with 70 record-level branches: parallel
  tool calls and out-of-order results stopped reading as forks, and the six
  real rewinds remained.
- A compaction root's parent is in `logicalParentUuid`, not `parentUuid`.
- Per-turn richness, its answer: prose whole, one line per tool call,
  thinking and tool results left out. The user has seen that output and has
  not ruled on it.

What it skipped or got wrong:

- It imports `claude_code_archeology` (`~/repo/github.com/bukzor/bukzor-tools`,
  `packages/pypi/claude-code-archeology`) by `PYTHONPATH`. Whether chatfs
  depends on that package, or reads the JSONL itself, is yours to settle.
- "Did a person type this" is a prefix list (`INJECTED_PREFIXES`), grown
  from one session. A `!` shell command still renders as raw
  `<bash-input>`.
- Compaction summaries vanish silently; `.data/` is absent; sub-agent
  transcripts (`<session-id>/subagents/agent-*.jsonl`) are ignored.
- It wrote into a directory the caller named, not a chatfs cache. The
  consumer above wants the chat dir carried into a repo;
  `docs/how-to-chatfs.md` ("Where it lands") describes how a chat dir
  travels today.
- No tests, no command name, none of this repo's stage split.

**Yours to decide, with the user in the window:** the Open Questions above
(locator, richness, provider name) and the dependency question. Ask them;
they are present for that.

**Boundaries:** this repo only. Commit your own paths as you go; do not
push. `docs/how-to-chatfs.md` and the provider list in `README.md` are in
scope once the command works.

**Done when:** a documented command renders
`~/.claude/projects/-home-bukzor-claude/b134421a-abf7-4d95-9b9a-b44022e5f2ef.jsonl`
with this repo's checks passing, and this todo is closed the way
`Skill(llm-subtask)` closes one. Before closing, fill in the sections
below; the launching session reads only them and your commits.

### Steps

### Decisions

### Open Questions

### Final report
