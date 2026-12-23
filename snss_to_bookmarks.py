#!/usr/bin/env python3
"""Convert a Chrome/Edge SNSS session file into a window-based bookmarks file.

Output is a Netscape bookmarks HTML file (importable by Chrome and Edge):
one folder per browser window, one bookmark per tab, in tab order.

READ-ONLY on the input. Chrome keeps the live Session_* file locked, so run
this on a COPY of the file (see usage). Console output is counts only - no
URLs or titles are printed.

Usage:
    py -3 snss_to_bookmarks.py <session_file_copy> [-o out.html]
        [--include-closed] [--schemes http,https,file] [--min-tabs N] [--force]

Where Chrome keeps session files (Windows, per profile):
    %LOCALAPPDATA%\\Google\\Chrome\\User Data\\<Profile>\\Sessions\\Session_<id>
Edge uses %LOCALAPPDATA%\\Microsoft\\Edge\\User Data\\...

Format notes (assumptions - not an official Chromium reader):
  * File = b'SNSS' + int32 version, then commands: uint16 size, uint8 id,
    payload (size-1 bytes).
  * Command ids used: 0 tab->window, 2 tab index in window, 6 tab navigation
    (pickle), 7 selected navigation index, 12 pinned state, 16 tab closed,
    17 window closed. Everything else is ignored.
  * Layout was checked against Chrome 159 files only. Other versions may
    differ; unexpected records are counted, not fatal.
"""
import argparse
import html
import os
import struct
import sys
import time
from collections import defaultdict
from urllib.parse import urlsplit

CMD_SET_TAB_WINDOW = 0
CMD_SET_TAB_INDEX_IN_WINDOW = 2
CMD_UPDATE_TAB_NAVIGATION = 6
CMD_SET_SELECTED_NAV_INDEX = 7
CMD_SET_PINNED_STATE = 12
CMD_TAB_CLOSED = 16
CMD_WINDOW_CLOSED = 17

DEFAULT_SCHEMES = ('http', 'https', 'file', 'ftp')


class SessionError(Exception):
    """Raised for input problems the user can act on."""


def read_commands(data):
    """Yield (command_id, payload) from raw SNSS bytes. Stops at damage."""
    if data[:4] != b'SNSS':
        raise SessionError('not an SNSS session file (missing SNSS header)')
    pos = 8
    while pos + 2 <= len(data):
        size = struct.unpack_from('<H', data, pos)[0]
        pos += 2
        if size == 0 or pos + size > len(data):
            break  # truncated or damaged tail; keep what we have
        yield data[pos], data[pos + 1:pos + size]
        pos += size


def parse_navigation(payload):
    """Return (tab_id, nav_index, url, title) from a tab-navigation record."""
    off = 4  # pickle payload-size header
    tab_id, index = struct.unpack_from('<ii', payload, off)
    off += 8
    url_len = struct.unpack_from('<i', payload, off)[0]
    off += 4
    if url_len < 0 or off + url_len > len(payload):
        raise ValueError('bad url length')
    url = payload[off:off + url_len].decode('utf-8', 'replace')
    off += (url_len + 3) & ~3  # strings are padded to 4 bytes
    title_len = struct.unpack_from('<i', payload, off)[0]
    off += 4
    if title_len < 0 or off + title_len * 2 > len(payload):
        raise ValueError('bad title length')
    title = payload[off:off + title_len * 2].decode('utf-16le', 'replace')
    return tab_id, index, url, title


def load_session(path):
    """Parse a session file into a dict of per-tab and per-window state."""
    try:
        with open(path, 'rb') as fh:
            data = fh.read()
    except PermissionError as exc:
        raise SessionError(
            'cannot read %s (locked by Chrome?). Copy the file first, e.g. '
            'with a copy tool that allows shared reads, then run on the copy.'
            % path) from exc

    navs = defaultdict(dict)       # tab_id -> {nav_index: (url, title)}
    selected = {}                  # tab_id -> selected nav index
    tab_window = {}                # tab_id -> window_id
    tab_order = {}                 # tab_id -> index within window
    pinned = set()
    closed_tabs, closed_windows = set(), set()
    bad_records = 0

    for cmd, payload in read_commands(data):
        try:
            if cmd == CMD_UPDATE_TAB_NAVIGATION:
                tab_id, idx, url, title = parse_navigation(payload)
                navs[tab_id][idx] = (url, title)
            elif cmd == CMD_SET_SELECTED_NAV_INDEX:
                tab_id, idx = struct.unpack_from('<ii', payload, 0)
                selected[tab_id] = idx
            elif cmd == CMD_SET_TAB_WINDOW:
                win_id, tab_id = struct.unpack_from('<ii', payload, 0)
                tab_window[tab_id] = win_id
            elif cmd == CMD_SET_TAB_INDEX_IN_WINDOW:
                tab_id, idx = struct.unpack_from('<ii', payload, 0)
                tab_order[tab_id] = idx
            elif cmd == CMD_SET_PINNED_STATE:
                tab_id = struct.unpack_from('<i', payload, 0)[0]
                if payload[4:5] not in (b'', b'\x00'):
                    pinned.add(tab_id)
                else:
                    pinned.discard(tab_id)
            elif cmd == CMD_TAB_CLOSED:
                closed_tabs.add(struct.unpack_from('<i', payload, 0)[0])
            elif cmd == CMD_WINDOW_CLOSED:
                closed_windows.add(struct.unpack_from('<i', payload, 0)[0])
        except (struct.error, ValueError):
            bad_records += 1

    return {
        'navs': navs, 'selected': selected, 'tab_window': tab_window,
        'tab_order': tab_order, 'pinned': pinned,
        'closed_tabs': closed_tabs, 'closed_windows': closed_windows,
        'bad_records': bad_records, 'bytes': len(data),
    }


def build_windows(state, include_closed, schemes, min_tabs):
    """Group tabs by window. Returns (windows, stats).

    windows: list of lists of dicts(url, title, pinned), in window-id order.
    """
    stats = defaultdict(int)
    by_window = defaultdict(list)
    for tab_id, nav in state['navs'].items():
        win_id = state['tab_window'].get(tab_id, -1)
        is_closed = (tab_id in state['closed_tabs']
                     or win_id in state['closed_windows'])
        if is_closed and not include_closed:
            stats['skipped_closed'] += 1
            continue
        idx = state['selected'].get(tab_id)
        url, title = nav[idx] if idx in nav else nav[max(nav)]
        scheme = urlsplit(url).scheme.lower()
        if scheme not in schemes:
            stats['skipped_scheme'] += 1
            continue
        order = state['tab_order'].get(tab_id, 1 << 30)
        by_window[win_id].append((order, tab_id, {
            'url': url, 'title': title or url,
            'pinned': tab_id in state['pinned']}))

    windows = []
    for win_id in sorted(by_window):
        tabs = [t for _, _, t in sorted(by_window[win_id],
                                        key=lambda r: (r[0], r[1]))]
        if len(tabs) < min_tabs:
            stats['skipped_small_windows'] += 1
            stats['skipped_small_window_tabs'] += len(tabs)
            continue
        windows.append(tabs)
    stats['windows'] = len(windows)
    stats['tabs'] = sum(len(w) for w in windows)
    return windows, stats


def render_bookmarks(windows, root_title, add_date):
    """Render the Netscape bookmarks HTML text."""
    esc = html.escape
    out = [
        '<!DOCTYPE NETSCAPE-Bookmark-file-1>',
        '<!-- Generated by snss_to_bookmarks.py. Safe to re-import. -->',
        '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
        '<TITLE>Bookmarks</TITLE>',
        '<H1>Bookmarks</H1>',
        '<DL><p>',
        '    <DT><H3 ADD_DATE="%d">%s</H3>' % (add_date, esc(root_title)),
        '    <DL><p>',
    ]
    width = max(3, len(str(len(windows))))
    for number, tabs in enumerate(windows, 1):
        name = 'Window %0*d (%d tabs)' % (width, number, len(tabs))
        out.append('        <DT><H3 ADD_DATE="%d">%s</H3>' % (add_date, esc(name)))
        out.append('        <DL><p>')
        for tab in tabs:
            title = ('[pinned] ' if tab['pinned'] else '') + tab['title']
            out.append('            <DT><A HREF="%s" ADD_DATE="%d">%s</A>' % (
                esc(tab['url'], quote=True), add_date, esc(title)))
        out.append('        </DL><p>')
    out.extend(['    </DL><p>', '</DL><p>', ''])
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('session_file', help='copy of a Session_* file')
    ap.add_argument('-o', '--output', help='output .html (default: next to '
                    'the input, named <input>.bookmarks.html)')
    ap.add_argument('--include-closed', action='store_true',
                    help='also include tabs marked closed in the session')
    ap.add_argument('--schemes', default=','.join(DEFAULT_SCHEMES),
                    help='comma list of URL schemes to keep (default: %(default)s)')
    ap.add_argument('--min-tabs', type=int, default=1,
                    help='skip windows with fewer tabs (default: 1)')
    ap.add_argument('--force', action='store_true',
                    help='overwrite the output file if it exists')
    args = ap.parse_args(argv)

    src = os.path.abspath(args.session_file)
    out = os.path.abspath(args.output or src + '.bookmarks.html')
    if os.path.normcase(src) == os.path.normcase(out):
        print('refusing: output path equals input path', file=sys.stderr)
        return 2
    if os.path.exists(out) and not args.force:
        print('refusing to overwrite %s (use --force)' % out, file=sys.stderr)
        return 2

    schemes = {s.strip().lower() for s in args.schemes.split(',') if s.strip()}
    try:
        state = load_session(src)
        windows, stats = build_windows(
            state, args.include_closed, schemes, max(1, args.min_tabs))
    except SessionError as exc:
        print('error: %s' % exc, file=sys.stderr)
        return 1

    root = 'Session %s' % os.path.basename(src)
    text = render_bookmarks(windows, root, int(time.time()))
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(text)

    print('input bytes=%d tabs_with_navigation=%d bad_records=%d' % (
        state['bytes'], len(state['navs']), state['bad_records']))
    print('written windows=%d tabs=%d' % (stats['windows'], stats['tabs']))
    print('skipped closed=%d scheme=%d small_windows=%d (tabs in them=%d)' % (
        stats['skipped_closed'], stats['skipped_scheme'],
        stats['skipped_small_windows'], stats['skipped_small_window_tabs']))
    print('output=%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
