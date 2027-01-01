---
status: observed
first-recorded: 2026-06-20
last-checked: 2026-07-11
previously-claimed:
  - text:
      "`[0][4][4][0][0]` | created, unix seconds — wrong: it is revisionTime
      (modification), not creation"
    when: 2026-07-03
evidence:
  - aistudio.cdp.jsonl # line 426: ResolveDriveResource body, prompt 1vU6BlpV69d2MvI6L_oYGo_E-ZqmaI3eR
  - chatfs.demo/aistudio/.chat/1vU6BlpV69d2MvI6L_oYGo_E-ZqmaI3eR/.data/conversation.raw.json # live re-capture, same prompt
  - ../../aistudio-schema/rosetta/convert.py # independently-derived, ground-truth-verified schema (cross-check below)
---

# AI Studio prompt payload is JSPB (positional arrays)

An AI Studio prompt is Drive-backed: the whole conversation arrives in a single
`ResolveDriveResource` RPC response, mime `application/json+protobuf` (JSPB —
**positional arrays, not keyed objects**). The pluck step
(`chatfs_aistudio_layout.pluck_conversation`) emits that one decoded array; the
splat reads it by field index.

The endpoint is generic (index/recents calls reuse it), so identity is by **body
shape**, not URL alone: the prompt payload is the one whose `[0][0]` is
`"prompts/<id>"`.

## Field map

Document (`body`):

| path              | meaning                                                                                                                                                                   |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `[0][0]`          | `"prompts/<id>"` (shape guard / id)                                                                                                                                       |
| `[0][3]`          | run settings; `[0][3][2]` = model slug (`models/gemini-3-flash-preview`)                                                                                                  |
| `[0][4][0]`       | title                                                                                                                                                                     |
| `[0][4][2][0]`    | author display name                                                                                                                                                       |
| `[0][4][4][0][0]` | `lastModified.revisionTime`, unix seconds — **not** creation time; advances on every turn. True creation is the first turn's `createTime` (turn field `[32]`, see below). |
| `[0][13]`         | `[live_turns, draft]` — a 2-slot pair                                                                                                                                     |
| `[0][13][0]`      | the live turn list                                                                                                                                                        |
| `[0][13][1]`      | a single empty `"user"` draft turn (skip it)                                                                                                                              |

Turn (each turn is a 36-field array):

| index  | meaning                                                                                                                                                    |
| ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `[0]`  | text content (markdown)                                                                                                                                    |
| `[8]`  | role: `"user"` \| `"model"`                                                                                                                                |
| `[16]` | real name **`finishReason`** (see below) — `1` on a model **answer** turn, `null` otherwise, in every turn observed so far                                 |
| `[18]` | token count                                                                                                                                                |
| `[19]` | `1` on a model **thought** (reasoning) turn                                                                                                                |
| `[32]` | `createTime` — `[seconds-string, nanos]`, per-turn; `chunks[0][32]` is the conversation's true creation time (used by `chatfs_aistudio_layout.index_item`) |

A turn is classified user / answer / thought from `[8]`/`[16]`/`[19]`; see
`chatfs_aistudio_conversation_splat.py` (`turn_kind`), which encodes these
indices as named constants (`TURN_IS_ANSWER` for `[16]`) and treats a model turn
that is neither answer nor thought as a parser gap (raises).

**Cross-check finding (2026-07-03):** `../../aistudio-schema/rosetta/convert.py`
independently derived and ground-truth-verified (against a live `?alt=json`
response) that this same slot's real proto field name is `finishReason`, not a
bespoke answer flag. `TURN_IS_ANSWER == 1` is an empirical proxy that happens to
hold in every capture seen so far (both `1vU6BlpV...` captures: `{None, 1}` are
the only two values ever observed at this slot). If `finishReason` is a real
enum, other terminal states (`MAX_TOKENS`, `SAFETY`, error) would plausibly show
up as other non-`1`/non-`null` values on some future capture — which
`turn_kind`'s `== 1` check would then fail to classify as `answer`, falling
through to its `raise`. Not yet observed; the fragility is latent, not
confirmed. See parity-ladder todo.kb.

## Turn order is linear -- no fork/branch representation (2026-07-11)

`[0][13]` is a 2-slot pair, `[live_turns, draft]` -- there is no third slot for
abandoned branches. Checked against the 15-turn demo capture
(`chatfs.demo/aistudio/.chat/1vU6BlpV69d2MvI6L_oYGo_E-ZqmaI3eR/.data/conversation.json`):
`chunks[]` is a flat array in strictly increasing `createTime` order (user,
thought, answer, repeating), and no `Turn` field names a parent/child/sibling
relationship at all (contrast claude's `parent_message_uuid`, chatgpt's
`mapping`). Editing/regenerating a past turn in the AI Studio UI therefore has
nowhere to put a superseded version -- unlike claude/chatgpt, which persist dead
forks alongside the live path, AI Studio's wire shape can only ever encode one
line of history per prompt.

This is an inference from data shape, not a captured edit/regenerate round-trip
(not yet observed directly) -- promote to `settled` if a future capture of an
edited AI Studio prompt confirms the prior version is gone rather than
preserved. Consequence: `chatfs_aistudio_conversation_render.py` builds a
straight predecessor chain instead of a real tree; `chatfs_render.py`'s
fork-fact machinery (replies/supersedes footers) degenerates to a no-op on every
node, by construction, not by omission.

## Caveats (single capture)

- 36-field turn width and the index positions are from one prompt; treat as
  `observed`, not `settled`.
- Reasoning headers: each thought turn opens with a `**bold**` title the splat
  lifts into the disclosure `<summary>` and strips from the body.
- The thought↔answer 1:1 ratio here is not guaranteed — see
  `reasoning-turn-mapping-differs-by-provider.md`.

## Home for aistudio-specific knowledge

Per the `claude-*` precedent in this collection (`claude-meta-field-shapes.md`,
`claude-sidebar-fires-…`), provider facts are **filename-prefixed within the
shared collections**, not given a separate `aistudio.kb/` folder. New AI Studio
data-shape facts → `claims.kb/aistudio-*.md`; new AI Studio implementation
lessons → `learnings.kb/`.
