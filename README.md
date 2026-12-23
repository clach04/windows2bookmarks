# windows2bookmarks

A tiny Chrome/Edge extension that exports every open window and tab as a
Netscape bookmarks HTML file, one folder per window. It reads the LIVE browser state,
so it works while the browser is running and its session files are locked.

  * No build step, no npm, no dependencies, no network access.
  * Three small files: `manifest.json`, `popup.html`, `popup.js`.
  * Companion to session_export.py / snss_to_bookmarks.py (which reads Chrome session files from disk).

## Permission it asks for

  * `tabs` - needed to read each tab's URL and title. That means the
    extension CAN see the address and title of every tab in the profile.
    It does nothing with them except build the file you download.
  * No host permissions, no storage, no network, no content scripts.
  * `incognito` is `not_allowed`, so incognito windows are not exported.

Read the source before loading it. It is about 200 lines in total (original version 1 is ~150).

## Install (unpacked)

 1. Open `chrome://extensions` in the profile whose windows you want to export.
 2. Turn on Developer mode.
 3. Click Load unpacked and pick `windows2bookmarks` where this source checkout is located.

The extension is per profile. Repeat in each profile you want to export.
For Edge use `edge://extensions` and the same steps.

### Firefox (temporary add-on, untested)

Firefox needs a file named `manifest.json` with a gecko ID, so it uses
`manifest.firefox.json` instead of the Chrome `manifest.json`. There is no
build script; do it by hand:

 1. Make a new empty folder outside this checkout.
 2. Copy `popup.html` and `popup.js` into it.
 3. Copy `manifest.firefox.json` into it and rename the copy to `manifest.json`.
 4. Open `about:debugging#/runtime/this-firefox`, click Load Temporary Add-on,
    and pick that folder's `manifest.json`. It is removed when Firefox closes.

Needs Firefox 109 or later (Manifest V3). Manifest V2 is not supported. A
permanent install needs the add-on signed by Mozilla, which is not set up.
Keep the `version` in both manifests the same.

## Use

 1. Click the toolbar icon (it may be under the puzzle-piece menu). A small popup opens.
 2. Click one scope button. The file downloads at once and the popup shows a
    one-line confirmation (tab count, window count, filename):
      * "All tabs by window" (first, default) - every window, one folder per window.
      * "This window" - only the window you are in, tabs directly in the root folder.
      * "All tabs (flat)" - every tab from every window in one list, no window folders.
 3. Files are named `YYYYMMDD-HHMMSS-<browser>-<scope>.html`, for example
    `20261222-181500-edge-tabs-by-window.html`. The browser name is a best-effort
    guess (chrome, edge, brave, opera, vivaldi, firefox) and falls back to `chrome`.
 4. Optional: tick "Include internal pages" to keep `chrome://`, `about:` and
    extension URLs. They are left out by default because browsers often drop
    them on import. The box resets to off each time the popup opens.
 5. Optional: tick "Markdown (.md) instead of bookmarks HTML" to get a Markdown
    file (same structure: a title heading, a heading per window for "All tabs
    by window", then a bullet list of links) with an `.md` extension. It also
    resets to off each time the popup opens.

Import in Chrome with menu, Bookmarks and lists, Import bookmarks and
settings, Bookmarks HTML file. If sync is on for that profile the imported
bookmarks upload to the account, so consider a profile without sync.

## What ends up in the file

  * "All tabs by window": windows are numbered in window-id order: `Window 001 (14 tabs)`.
  * "This window" and "All tabs (flat)": tabs go directly in the root folder, in
    window-id then tab-strip order.
  * Minimized windows get a `[minimized]` suffix. Pinned tabs get `[pinned]`.
  * Tabs are in their tab-strip order. Discarded (unloaded) tabs are included
    with their saved title and URL.
  * Tab groups are not recorded (that would need the `tabGroups` permission).

## Limits

  * Not executed or tested in a browser yet by the author. The two pure
    functions, `buildModel` and `render` in `popup.js`, mirror the logic of
    the Python tool, which has unit tests. Check the first export by eye.
  * With about a thousand tabs the page may take a few seconds to read them.
  * It exports the profile it is installed in, not all profiles.

## Privacy

The downloaded file contains every URL and title that was open. Keep it out
of shared folders and repositories, and delete it when you are done.

--------

# snss_to_bookmarks

Turn a Chrome or Edge session file into a bookmarks file, one folder per
browser window and one bookmark per tab. Useful for seeing what is in a huge
session, saving it, or reopening it a window at a time.

  * Read-only on your browser data. It never writes to the input file.
  * Standard library only (Python 3). Nothing to install.
  * Prints counts only. URLs and titles go into the output file, not the console.

The session format is not documented by Chrome. This tool is based on
inspection of Chrome 159 files and is not an official reader. Treat the output
as a convenience, not a guarantee.

## Easiest: session_export.py

`session_export.py` does the finding and converting in one step. It reads the
browser's files directly (read-only) and needs no copy. Run from this folder:

```
py -3 session_export.py --list-profiles
py -3 session_export.py --list-files --profile "Profile 2"
py -3 session_export.py --profile "Profile 2" -o C:\temp\windows.html
```

  * `--list-profiles` shows each profile folder and its display name under
    `"%LOCALAPPDATA%\Google\Chrome\User Data"`. `--profile` accepts either.
  * `--list-files` shows every `Session_` file with its size, time and whether
    it is `readable` or `LOCKED`.
  * With no `--file` it uses the newest READABLE file. The file the running
    browser is writing is locked and is skipped automatically, so you get the
    previous run's session (what you had open before the last restart).
  * `--file Session_<id>` picks a specific file. `--backup-dir DIR` also keeps
    a copy of the chosen file, because Chrome prunes old ones.
  * `--browser edge` switches to Edge. `--user-data-dir` overrides the folder.
  * The converter options (`--include-closed`, `--schemes`, `--min-tabs`,
    `--force`) work here too.

### What about the running browser's current tabs?

The live session file cannot be read while the browser runs. Chrome opens it
so that no other program may read it, and no read flag overrides that on
Windows. The ways around it (volume shadow copies, raw disk reads) need admin
rights and look like malware behavior to endpoint security, so this tool does
not use them.

To export what is open right now, use the companion web extension `windows2bookmarks`.
It asks the browser directly for its windows and tabs, so no file is involved.
The alternative is to quit the browser completely, after which the last live file becomes readable.

## Manual steps

The sections below do the same thing by hand and explain the pieces.

All commands are PowerShell. Replace `<...>` placeholders.

### 1. Find the profile folder

Chrome keeps each profile in its own folder under
`"%LOCALAPPDATA%\Google\Chrome\User Data"` (`Default`, `Profile 1`, `Profile 2`, ...).

  * Windows: `%LOCALAPPDATA%\Google\Chrome\User Data` (which typically expands to `C:\Users\<username>\AppData\Local\Google\Chrome\User Data`)
  * Linux: `~/.config/google-chrome` (Note: If installed via Snap or Flatpak, check `~/snap/chromium` or `~/.var/app/com.google.Chrome/config/google-chrome` instead.)
  * macOS: `~/Library/Application Support/Google/Chrome`

List them with their display names:

```
$ud = "$env:LOCALAPPDATA\Google\Chrome\User Data"
$ls = Get-Content "$ud\Local State" -Raw | ConvertFrom-Json
$ls.profile.info_cache.PSObject.Properties | ForEach-Object { "{0,-12} {1}" -f $_.Name, $_.Value.name }
```

Example output (illustrative):

```
Default      Person 1
Profile 2    Work
```

The display name is what you see in Chrome's profile picker. Pick the folder
that holds the tabs you want.

### 2. List the session files

```powershell
Get-ChildItem "$ud\Profile 2\Sessions" -File | Sort-Object LastWriteTime | Select-Object Name, Length, LastWriteTime
```

What you will see:

  * `Session_<id>` files hold the windows and tabs. Bigger means more tabs.
  * `Tabs_<id>` files are separate tab data. Skip these, the tool wants `Session_` files.
  * The newest `Session_` file is usually the LIVE session that the running
    browser is writing right now. The one before it is normally the previous
    run (what you had open before the last restart).
  * Chrome prunes old files, so copy one you care about soon.

### 3. Copy the file you want

Chrome locks the live file, so work on a copy. This opens the file with shared
read access:

```powershell
$src = "$ud\Profile 2\Sessions\Session_<ID>"
$dst = "C:\temp\sessions\Session_<ID>"
New-Item -ItemType Directory -Path (Split-Path $dst) -Force | Out-Null
$in  = [System.IO.File]::Open($src, 'Open', 'Read', 'ReadWrite,Delete')
$out = [System.IO.File]::Create($dst)
$in.CopyTo($out); $out.Close(); $in.Close()
```

If this fails with "being used by another process", that file is the live one.
Either copy the previous `Session_` file instead, or quit the browser
completely (no `chrome.exe` left in Task Manager) and copy afterward. After a
clean quit the file that was live becomes the last session.

### 4. Convert

```
py -3 snss_to_bookmarks.py "C:\temp\sessions\Session_<ID>" -o "C:\temp\sessions\windows.html"
```

Example output (illustrative):

```
input bytes=2400000 tabs_with_navigation=260 bad_records=0
written windows=12 tabs=240
skipped closed=15 scheme=5 small_windows=0 (tabs in them=0)
output=C:\temp\sessions\windows.html
```

How to read it:

  * `tabs_with_navigation` is every tab the file knows about, open or closed.
  * `written` is what ended up in the HTML.
  * `skipped closed` are tabs the session marks as closed. `scheme` are tabs
    whose URL is not http, https, file or ftp (for example `chrome://` pages).
  * `bad_records` should be 0. A few is usually harmless. Many means the file
    layout differs from what the tool expects.

### 5. Import the result

In Chrome: menu, Bookmarks and lists, Import bookmarks and settings, then
"Bookmarks HTML file". You get a folder per window under the imported root.

Warning: if sync is on for that profile, importing roughly a thousand
bookmarks uploads them to your account. Consider importing into a profile
without sync, or opening the HTML file directly in a browser to click through
links without importing at all.

## Options

  * `-o FILE` - output path. Default is the input path plus `.bookmarks.html`.
  * `--include-closed` - also include tabs the session marks as closed.
  * `--schemes LIST` - comma list of URL schemes to keep. Default
    `http,https,file,ftp`. Add `chrome,about` to keep internal pages.
  * `--min-tabs N` - skip windows with fewer than N tabs. Handy to drop
    one-tab leftovers, for example `--min-tabs 2`.
  * `--force` - overwrite the output file. Without it an existing file is
    never overwritten, and the output can never equal the input.

## Edge

Same format, different folder:

| Browser | Session folder                                               |
|---------|--------------------------------------------------------------|
| Chrome  | `%LOCALAPPDATA%\Google\Chrome\User Data\<Profile>\Sessions`  |
| Edge    | `%LOCALAPPDATA%\Microsoft\Edge\User Data\<Profile>\Sessions` |

For Edge set `$ud = "$env:LOCALAPPDATA\Microsoft\Edge\User Data"` and repeat
the steps above. I have only tested Chrome files.

## Troubleshooting

  * `cannot read ... (locked by Chrome?)` - you pointed at the live file. Copy
    a file first (step 3) and run on the copy.
  * `not an SNSS session file` - wrong file. Use a `Session_` file, not
    `Tabs_`, `History` or anything else.
  * `written windows=0 tabs=0` - the file may be a tiny live session, a
    different profile than you meant, or all tabs are marked closed. Try the
    previous `Session_` file, or add `--include-closed`.
  * `refusing to overwrite` - add `--force` or choose another `-o`.
  * Window count looks off - windows are numbered in the order the session
    lists them. They carry no names in the file.

## Run the tests

From this folder:

```
py -3 -m unittest test_snss_to_bookmarks -v
```

The tests build tiny synthetic session files, so they touch no real browsing
data. A few lines of converter output appear between test lines. That is
expected.
