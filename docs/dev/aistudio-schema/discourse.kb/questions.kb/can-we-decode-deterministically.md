---
candidate-resolutions:
  - claims.kb/alt-json-yields-named-projection.md
  - claims.kb/offline-decode-needs-curation.md
depends: [claims.kb/field-names-absent-client-side.md]
tags: [aistudio, decode, goal, doubt]
---

Can an AI Studio conversation be decoded into fully-named fields
deterministically, without reverse engineering — and ideally offline from a
capture, without out-of-band auth?

**Open / partly answered.**

- _Live:_ yes — `?alt=json` returns the named projection
  (`claims.kb/alt-json-yields-named-projection.md`). But it needs a live call
  with extracted auth, which the user wants to avoid as a routine path.
- _Offline from a capture:_ no, not directly — the field names are absent
  client-side (`claims.kb/field-names-absent-client-side.md`).

The Rosetta path was tried (2026-06-23,
`sources.kb/rosetta-correlation-experiment.md`): fetch one prompt as both JSPB
and `?alt=json`, align to derive a static position→name map, then decode offline
forever. The finding splits the question:

- _Deterministic per-decode:_ **yes** — once a curated `slot → field` map
  exists, decoding any captured JSPB is mechanical (`rosetta/convert.py`).
- _Without reverse engineering:_ **no** — positional alignment alone is
  ambiguous wherever a field is absent from the sample
  (`claims.kb/ordering-alignment-is-ambiguous.md`), so the map must be curated
  and cross-checked against the bundle
  (`claims.kb/offline-decode-needs-curation.md`).

So the offline goal is met in practice, at the cost of a one-time RE pass; the
"no RE" form is refuted for the alignment-only approach. Partially tested:
`rosetta/` now holds two golden pairs concurrently — `ResolveDriveResource` (one
prompt) and `ListPrompts` (an index page) — both passing `verify.py` against the
_same_ SCHEMA (`../../devlog/2026-07-11-001-rosetta-holds-n-golden-pairs.md`),
real evidence the SCHEMA generalizes across structurally different subjects
(populated vs. empty `chunkedPrompt`, singular vs. repeated top-level shape).
Still untested: a repeated field, a oneof, or a field present in one encoding
and absent in the other — none of the current pairs specifically exercise those,
so the question stays **open**.
