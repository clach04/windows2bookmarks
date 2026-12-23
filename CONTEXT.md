# Windows2Bookmarks

A browser extension that turns the tabs currently open in a browser profile into a bookmarks file the user downloads. It exists so open windows and tabs can be saved and later restored as bookmarks.

## Language

**Export**:
One download of a file built from the open tabs, triggered by a single click on a scope button.
_Avoid_: Backup, dump, save

**Scope**:
Which open tabs an Export covers. There are exactly three: All tabs by window, This window, All tabs (flat).
_Avoid_: Range, mode, filter

**All tabs by window**:
The default Scope. Every tab in every window, grouped so each window is its own folder.
_Avoid_: All windows, all tabs in all windows

**This window**:
The Scope covering only the tabs of the window the popup was opened from.
_Avoid_: Current window, active window

**All tabs (flat)**:
The Scope covering every tab from every window in one list, with no per-window folders.
_Avoid_: All tabs merged, all tabs no folders

**Format**:
The kind of file an Export produces: bookmarks HTML (default) or Markdown. Chosen independently of the Scope.
_Avoid_: Type, output mode

**Popup**:
The small panel that opens when the toolbar icon is clicked, holding one button per Scope and a confirmation line shown after an Export.
_Avoid_: Export page, dialog
