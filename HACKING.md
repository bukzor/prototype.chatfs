# Hacking on chatfs

**Last Updated:** 2026-08-07

## Setup

To _use_ chatfs rather than develop it, see [docs/how-to-chatfs.md] — the
working pipeline is `packages/chatfs-cli/`; `uv sync` installs its
`chatfs-provider-<provider>-<noun>-<verb>` commands.

**Prerequisites:**

- Python 3.12+
- Node 22+
- uv (Python package manager), pnpm (Node package manager)

**Install dependencies** — from the repo root:

```bash
uv sync        # Python workspace members, into .venv/
pnpm install   # Node workspace (har-browse)
```

`direnv` (`.envrc`) puts `.venv/bin`, `node_modules/.bin`, and `bin/` on your
PATH; that's how `har-browse` becomes callable.

**No API key is needed.** Capture drives your own logged-in browser session via
CDP — see [docs/how-to-chatfs.md]. (Earlier prototypes used a `sessionKey`
cookie against the claude.ai API; that approach is abandoned and survives only
in `trash/`.)

## Project Structure

```
packages/
├── chatfs-cli/              # Python: the capture→splat→render pipeline (import package `chatfs`)
├── chatfs-fuser/            # Rust: idiomatic wrapper on fuser (FUSE library)
│   ├── src/
│   │   ├── lib.rs
│   │   ├── fuse_impl.rs     # FUSE operations
│   │   ├── filesystem.rs    # Filesystem abstraction
│   │   ├── inode_table/     # Inode management
│   │   └── resolve/         # Path resolution
│   └── examples/            # Static tree, dynamic, procfs demos
├── bukzor.chatgpt-export/   # Python: manual HAR→jsonl export (har2jsonl; unreferenced by the live capture path)
├── har-browse/              # Node/Playwright: HAR capture (BB1)
docs/
├── how-to-chatfs.md         # User-facing: pulling conversations down today
└── dev/
    ├── design.kb/           # Layered design knowledge
    ├── design-incubators/   # Active design explorations
    │   └── chatfs-cli-mockup/  # Where chatfs-cli incubated; demo fixtures remain
    ├── background.kb/       # Technology primers
    ├── technical-policy.kb/ # Cross-cutting guidance
    └── devlog/              # Session history
```

See [docs/dev/design.kb/] for architecture details.

## Formatting

```bash
pre-commit run --all-files   # .pre-commit-config.yaml
```

Running it is optional: on every push, [lint.yaml] does the same, and pushes a
commit with whatever it changed -- so `git pull --rebase` before pushing again.
It refuses to push if a second run would change anything more.

[lint.yaml]: .github/workflows/lint.yaml

## Running Tests

**Rust (chatfs-fuser):**

```bash
cd packages/chatfs-fuser
cargo test
cargo run --example static_tree  # mount a static demo tree
```

**Python (chatfs-cli, bukzor.chatgpt-export):**

```bash
pytest          # whole workspace, from the repo root
basedpyright    # likewise; clean repo-wide, docs/ exploration scripts included
```

`typesafety/` tests (pyright-driven, e.g. `packages/chatfs-cli/typesafety/`)
don't run under the root-level `pytest` above -- `pytest-pyright`'s collection
check is relative to cwd, not repo root. Run them from the owning package:
`cd packages/chatfs-cli && pytest typesafety`.

### Understanding Data Flow

**Pipeline:** BB1 (capture) → BB2 (extract) → BB3 (render)

```
Browser session (Playwright sidecar)
  → capture artifact (HAR/trace)          [BB1]
  → canonical conversation graph (JSON)   [BB2]
  → markdown files + metadata in cache    [BB3]
  → served via FUSE mount
```

See [docs/dev/design.kb/040-design.kb/black-box-decomposition.md] for details.

### Working with the Cache

Sync is explicit — touch a conversation file to trigger refresh. Reads always
serve from cache, never hit the network.

See [docs/dev/design.kb/040-design.kb/sync-control-plane.md] for cache structure
and sync triggers.

## Architecture

**Rust FUSE daemon** mounts conversations as a filesystem. A **Node/Playwright
sidecar** handles browser-driven capture.

**Pipeline:** BB1 (capture) → BB2 (extract) → BB3 (render)

- **BB1 (capture):** Browser automation produces capture artifacts (HAR/trace)
- **BB2 (extract):** Parses artifacts into canonical conversation graph
- **BB3 (render):** Writes markdown files and metadata to cache

**Key properties:**

- **No network on read:** All filesystem reads serve from cache
- **Explicit sync:** User triggers capture (e.g. `touch` a file), never a side
  effect of reading
- **Provider plugins:** Adding a provider means implementing BB1/BB2 — core is
  unchanged
- **Work enqueueing:** FUSE handlers stay fast; expensive work runs in a
  background job queue

See [docs/dev/design.kb/] for the layered design knowledge, with decision
rationale inline in each entry.

## Design Decisions

For detailed rationale on architectural choices, see:

- [docs/dev/design.kb/] - Layered design knowledge (mission → goals →
  requirements → design); decision rationale is inline with each entry
- [docs/dev/design-incubators/] - Unsolved problems being explored

## Contributing Workflow

1. Read relevant design docs in [docs/dev/design.kb/]
2. Implement changes
3. Test with JSONL layer pipeline
4. Update documentation if needed

**For major changes:**

- Discuss in docs/dev/design-incubators/ first
- Prototype multiple approaches
- Document decision rationale
