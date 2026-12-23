# TODO - future ideas

Not planned for the popup rework. Captured so they are not lost.

## Output formats

  * Markdown export (`.md`) as an alternative to Netscape bookmarks HTML.
    This is a format choice, not a fourth Scope. Filename extension changes,
    the timestamp-browser-scope naming stays the same.

## Browsers

  * Test the Firefox build (`manifest.firefox.json`) in a real Firefox; it
    is written but has not been run.
  * Firefox publishing: signing via addons.mozilla.org. New AMO submissions
    may need a `data_collection_permissions` entry under
    `browser_specific_settings.gecko` (check current AMO rules; it also
    raises the minimum Firefox version).
  * Replace the manual Firefox copy steps with a git branch for Firefox
    (as export-tabs-urls-phoenix does) if the manual steps get tedious.
  * Manifest V2 is deliberately not supported (Chromium dropped it;
    Firefox supports MV3 from 109).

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
