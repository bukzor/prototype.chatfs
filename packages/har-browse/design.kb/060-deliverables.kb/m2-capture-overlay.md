---
why:
  - ../050-components.kb/toy-capture.md
  - ../030-requirements.kb/capture-cut-completeness.md
  - ../030-requirements.kb/in-flow-termination.md
  - ../050-components.kb/howto-overlay.md
---

# M2 — Capture Overlay

Capture script injects a "done" button into the target page. Human clicks it to
signal capture is complete. The event stream is finalized with traffic from the
page's natural behavior. This proves the capture script can inject controls into
pages it doesn't own.

## Acceptance

- Capture script injects a button into the page (not present in toy server HTML)
- Injected button persists across page navigations (login redirects, multi-page
  flows)
- Human clicks the injected button to finalize capture
- The stream contains the `/api/conversation` response (from initial page load)
- Script waits for the button click before closing the context
- `--howto instructions.md` flag supported; when provided, renders site-specific
  guidance in the overlay
