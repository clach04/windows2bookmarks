# windows2bookmarks

A tiny Chrome/Edge extension that exports every open window and tab as a
Netscape bookmarks HTML file, one folder per window. It reads the LIVE browser state,
so it works while the browser is running and its session files are locked.

  * No build step, no npm, no dependencies, no network access.
  * Four small files: `manifest.json`, `background.js`, `export.html`, `export.js`.

## Permission it asks for

  * `tabs` - needed to read each tab's URL and title. That means the
    extension CAN see the address and title of every tab in the profile.
    It does nothing with them except build the file you download.
  * No host permissions, no storage, no network, no content scripts.
  * `incognito` is `not_allowed`, so incognito windows are not exported.

Read the source before loading it. It is about 150 lines in total.

## Install (unpacked)

 1. Open `chrome://extensions` in the profile whose windows you want to export.
 2. Turn on Developer mode.
 3. Click Load unpacked and pick `windows2bookmarks` where this source checkout is located.

The extension is per profile. Repeat in each profile you want to export.
For Edge use `edge://extensions` and the same steps.

## Use

 1. Click the toolbar icon (it may be under the puzzle-piece menu). A new tab opens.
 2. The page shows the window and tab counts it found.
 3. Click "Download bookmarks HTML". The file is named `windows-<date>-<time>.html`.
 4. Optional: tick "Include internal pages" to keep `chrome://`, `about:` and
    extension URLs. They are left out by default because browsers often drop
    them on import.

Import in Chrome with menu, Bookmarks and lists, Import bookmarks and
settings, Bookmarks HTML file. If sync is on for that profile the imported
bookmarks upload to the account, so consider a profile without sync.

## What ends up in the file

  * Windows are numbered in window-id order: `Window 001 (14 tabs)`.
  * Minimized windows get a `[minimized]` suffix. Pinned tabs get `[pinned]`.
  * Tabs are in their tab-strip order. Discarded (unloaded) tabs are included
    with their saved title and URL.
  * The export page's own tab is left out.
  * Tab groups are not recorded (that would need the `tabGroups` permission).

## Limits

  * Not executed or tested in a browser yet by the author. The two pure
    functions, `buildModel` and `render` in `export.js`, mirror the logic of
    the Python tool, which has unit tests. Check the first export by eye.
  * With about a thousand tabs the page may take a few seconds to read them.
  * It exports the profile it is installed in, not all profiles.

## Privacy

The downloaded file contains every URL and title that was open. Keep it out
of shared folders and repositories, and delete it when you are done.
