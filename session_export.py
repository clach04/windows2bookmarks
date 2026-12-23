#!/usr/bin/env python3
"""One-step helper: find a browser profile's newest readable Session_ file and
convert it to a window-based bookmarks HTML file (see snss_to_bookmarks.py).

It READS the browser's files directly and never writes to them. The file the
running browser is writing is locked by Chrome and cannot be read; the helper
detects that, skips it, and uses the newest file it CAN read (normally the
session from before the last restart). For the live state of a running
browser use the windows2bookmarks extension instead.

Examples (run from this folder, Windows):
    py -3 session_export.py --list-profiles
    py -3 session_export.py --list-files --profile "Profile 2"
    py -3 session_export.py --profile "Profile 2" -o C:\\temp\\windows.html
    py -3 session_export.py --browser edge --profile Default --backup-dir C:\\temp\\keep

Console output shows file names, sizes and counts only - no URLs or titles.
"""
import argparse
import datetime
import json
import os
import shutil
import sys

import snss_to_bookmarks as conv

BROWSERS = {'chrome': ('Google', 'Chrome'), 'edge': ('Microsoft', 'Edge')}


def say(text):
    """print() that cannot crash on odd characters in a profile name."""
    enc = sys.stdout.encoding or 'utf-8'
    print(text.encode(enc, 'replace').decode(enc, 'replace'))


def default_user_data_dir(browser):
    base = os.environ.get('LOCALAPPDATA')
    if not base:
        raise conv.SessionError(
            'LOCALAPPDATA is not set; pass --user-data-dir explicitly')
    vendor, name = BROWSERS[browser]
    return os.path.join(base, vendor, name, 'User Data')


def list_profiles(user_data_dir):
    """Return [{'folder', 'name', 'last_used'}] from the browser's Local State."""
    path = os.path.join(user_data_dir, 'Local State')
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            state = json.load(fh)
    except (OSError, ValueError) as exc:
        raise conv.SessionError('cannot read %s: %s' % (path, exc)) from exc
    profile = state.get('profile', {})
    rows = []
    for folder, info in sorted(profile.get('info_cache', {}).items()):
        rows.append({'folder': folder, 'name': info.get('name', ''),
                     'last_used': folder == profile.get('last_used')})
    if not rows:
        raise conv.SessionError('no profiles found in %s' % path)
    return rows


def resolve_profile(rows, wanted):
    """Pick a profile by folder name or display name (case-insensitive)."""
    if wanted is None:
        used = [r for r in rows if r['last_used']]
        if len(used) == 1:
            return used[0]
        raise conv.SessionError(
            'no single last-used profile; pass --profile (see --list-profiles)')
    key = wanted.strip().lower()
    hits = [r for r in rows
            if r['folder'].lower() == key or r['name'].lower() == key]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise conv.SessionError('no profile matches %r (see --list-profiles)' % wanted)
    raise conv.SessionError('%r matches %d profiles; use the folder name' % (
        wanted, len(hits)))


def session_files(profile_dir):
    """Session_* files newest first: [{'name','path','size','mtime'}]."""
    sdir = os.path.join(profile_dir, 'Sessions')
    if not os.path.isdir(sdir):
        raise conv.SessionError('no Sessions folder at %s' % sdir)
    files = []
    for entry in os.scandir(sdir):
        if entry.is_file() and entry.name.startswith('Session_'):
            st = entry.stat()
            files.append({'name': entry.name, 'path': entry.path,
                          'size': st.st_size, 'mtime': st.st_mtime})
    files.sort(key=lambda f: f['mtime'], reverse=True)
    return files


def is_readable(path):
    """True if we can open the file for reading right now."""
    try:
        with open(path, 'rb') as fh:
            fh.read(1)
        return True
    except OSError:
        return False


def pick_file(files, name=None):
    """Return (chosen, skipped_locked). Newest readable unless name is given."""
    if name:
        hits = [f for f in files if f['name'] == name]
        if not hits:
            raise conv.SessionError('no file named %s in the Sessions folder' % name)
        return hits[0], []
    skipped = []
    for f in files:
        if is_readable(f['path']):
            return f, skipped
        skipped.append(f)
    raise conv.SessionError(
        'all %d Session_ files are locked or unreadable' % len(files))


def fmt_time(ts):
    return datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--browser', choices=sorted(BROWSERS), default='chrome')
    ap.add_argument('--user-data-dir', help='override the "User Data" folder')
    ap.add_argument('--profile', help='folder name (Default, Profile 2) or '
                    'display name; default is the last-used profile')
    ap.add_argument('--list-profiles', action='store_true')
    ap.add_argument('--list-files', action='store_true',
                    help='list Session_ files with readable/locked status')
    ap.add_argument('--file', help='use this Session_ file name instead of '
                    'the newest readable one')
    ap.add_argument('--backup-dir', help='also copy the chosen session file '
                    'here (Chrome prunes old files)')
    ap.add_argument('-o', '--output', help='output .html (default: ./'
                    'sessions_<profile>_<timestamp>.html)')
    ap.add_argument('--include-closed', action='store_true')
    ap.add_argument('--schemes', default=','.join(conv.DEFAULT_SCHEMES))
    ap.add_argument('--min-tabs', type=int, default=1)
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args(argv)

    try:
        udd = args.user_data_dir or default_user_data_dir(args.browser)
        rows = list_profiles(udd)

        if args.list_profiles:
            for r in rows:
                say('%-12s %s%s' % (r['folder'], r['name'],
                                    '   (last used)' if r['last_used'] else ''))
            return 0

        prof = resolve_profile(rows, args.profile)
        files = session_files(os.path.join(udd, prof['folder']))

        if args.list_files:
            say('profile: %s' % prof['folder'])
            for f in files:
                state = 'readable' if is_readable(f['path']) else 'LOCKED'
                say('%-32s %12d bytes  %s  %s' % (
                    f['name'], f['size'], fmt_time(f['mtime']), state))
            return 0

        chosen, skipped = pick_file(files, args.file)
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        safe = prof['folder'].replace(' ', '_')
        out = args.output or os.path.abspath('sessions_%s_%s.html' % (safe, stamp))
        if os.path.exists(out) and not args.force:
            say('refusing to overwrite %s (use --force)' % out)
            return 2

        say('profile: %s' % prof['folder'])
        for f in skipped:
            say('skipped (locked): %s' % f['name'])
        say('using: %s (%d bytes, written %s)' % (
            chosen['name'], chosen['size'], fmt_time(chosen['mtime'])))

        if args.backup_dir:
            os.makedirs(args.backup_dir, exist_ok=True)
            dst = os.path.join(args.backup_dir, '%s_%s' % (safe, chosen['name']))
            if os.path.exists(dst) and not args.force:
                say('backup exists, leaving it: %s' % dst)
            else:
                shutil.copy2(chosen['path'], dst)
                say('backup: %s' % dst)

        state = conv.load_session(chosen['path'])
        schemes = {s.strip().lower() for s in args.schemes.split(',') if s.strip()}
        windows, stats = conv.build_windows(
            state, args.include_closed, schemes, max(1, args.min_tabs))
        text = conv.render_bookmarks(
            windows, 'Session %s %s' % (prof['folder'], chosen['name']),
            int(datetime.datetime.now().timestamp()))
        with open(out, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text)
    except conv.SessionError as exc:
        say('error: %s' % exc)
        return 1

    say('written windows=%d tabs=%d  skipped closed=%d scheme=%d' % (
        stats['windows'], stats['tabs'], stats['skipped_closed'],
        stats['skipped_scheme']))
    say('output=%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
