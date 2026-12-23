# TODO - future ideas

Not planned for the popup rework. Captured so they are not lost.

## Output formats

  * Markdown export (`.md`) as an alternative to Netscape bookmarks HTML.
    This is a format choice, not a fourth Scope. Filename extension changes,
    the timestamp-browser-scope naming stays the same.

## Browsers

  * Firefox support. Needs `browser_specific_settings.gecko.id` in the
    manifest, no `background.service_worker` (the popup design already
    removes the need for one), and `moz-extension:` / `about:` added to the
    internal-page filter. Test in Firefox.

## Structure

  * Optional mode that mirrors the "All tabs by window" structure (root
    folder, then a per-window folder) for the "This window" and
    "All tabs (flat)" Scopes, instead of putting tabs directly in the root
    folder.

## Quality

  * Unit tests for the pure logic (scope selection, folder structure,
    filename building, browser detection). Idea: move it to a small
    `core.js` usable from the popup and as a CommonJS module, and test it
    with Node's built-in `node:test` runner (no npm dependencies, no build
    step).

## Other

  * Tab groups (would need the `tabGroups` permission).
  * Remember the "Include internal pages" choice between popup opens
    (popup `localStorage` needs no extra permission). Currently it resets
    to off each time.
