"""Tests for session_export.py using a synthetic 'User Data' folder.

Run:  py -3 -m unittest test_session_export -v   (from this folder)
The lock tests use the Windows API and are skipped elsewhere.
"""
import contextlib
import ctypes
import json
import os
import shutil
import struct
import tempfile
import unittest

import session_export as se
import snss_to_bookmarks as conv
from test_snss_to_bookmarks import cmd, nav, session_bytes


@contextlib.contextmanager
def exclusive_lock(path):
    """Hold the file open with no sharing, like the running browser does."""
    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                                ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32,
                                ctypes.c_void_p]
    handle = k32.CreateFileW(path, 0x80000000, 0, None, 3, 0, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        raise OSError('could not take the lock for the test')
    try:
        yield
    finally:
        k32.CloseHandle(ctypes.c_void_p(handle))


def one_window(url, title):
    return session_bytes(cmd(0, struct.pack('<ii', 1, 1)),
                         nav(1, 0, url, title))


class SessionExportTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        state = {'profile': {'last_used': 'Profile 2', 'info_cache': {
            'Default': {'name': 'Person 1'},
            'Profile 2': {'name': 'Work'}}}}
        with open(os.path.join(self.root, 'Local State'), 'w', encoding='utf-8') as fh:
            json.dump(state, fh)
        self.sdir = os.path.join(self.root, 'Profile 2', 'Sessions')
        os.makedirs(self.sdir)
        self.old = self._session('Session_100', 1000, 'https://old.example/', 'Old')
        self.new = self._session('Session_200', 2000, 'https://new.example/', 'New')
        with open(os.path.join(self.sdir, 'Tabs_300'), 'wb') as fh:
            fh.write(b'x')  # must be ignored

    def _session(self, name, mtime, url, title):
        path = os.path.join(self.sdir, name)
        with open(path, 'wb') as fh:
            fh.write(one_window(url, title))
        os.utime(path, (mtime, mtime))
        return path

    def run_main(self, *extra):
        out = os.path.join(self.root, 'out.html')
        argv = ['--user-data-dir', self.root, '--profile', 'Profile 2',
                '-o', out] + list(extra)
        return se.main(argv), out

    def test_list_and_resolve_profiles(self):
        rows = se.list_profiles(self.root)
        self.assertEqual([r['folder'] for r in rows], ['Default', 'Profile 2'])
        self.assertEqual(se.resolve_profile(rows, 'work')['folder'], 'Profile 2')
        self.assertEqual(se.resolve_profile(rows, 'DEFAULT')['name'], 'Person 1')
        self.assertEqual(se.resolve_profile(rows, None)['folder'], 'Profile 2')
        with self.assertRaises(conv.SessionError):
            se.resolve_profile(rows, 'nope')

    def test_session_files_newest_first_and_filtered(self):
        files = se.session_files(os.path.join(self.root, 'Profile 2'))
        self.assertEqual([f['name'] for f in files], ['Session_200', 'Session_100'])

    def test_end_to_end_uses_newest(self):
        code, out = self.run_main()
        self.assertEqual(code, 0)
        with open(out, encoding='utf-8') as fh:
            text = fh.read()
        self.assertIn('new.example', text)
        self.assertNotIn('old.example', text)

    def test_file_option_and_backup(self):
        bdir = os.path.join(self.root, 'keep')
        code, out = self.run_main('--file', 'Session_100', '--backup-dir', bdir)
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(os.path.join(bdir, 'Profile_2_Session_100')))
        with open(out, encoding='utf-8') as fh:
            self.assertIn('old.example', fh.read())

    def test_unknown_file_is_an_error(self):
        code, _ = self.run_main('--file', 'Session_999')
        self.assertEqual(code, 1)

    @unittest.skipUnless(os.name == 'nt', 'needs the Windows file-sharing API')
    def test_locked_newest_is_skipped(self):
        files = se.session_files(os.path.join(self.root, 'Profile 2'))
        with exclusive_lock(self.new):
            self.assertFalse(se.is_readable(self.new))
            chosen, skipped = se.pick_file(files)
            self.assertEqual(chosen['name'], 'Session_100')
            self.assertEqual([f['name'] for f in skipped], ['Session_200'])
            code, out = self.run_main()
            self.assertEqual(code, 0)
            with open(out, encoding='utf-8') as fh:
                self.assertIn('old.example', fh.read())
            code, _ = self.run_main('--file', 'Session_200', '--force')
            self.assertEqual(code, 1)  # asked for the locked one explicitly

    @unittest.skipUnless(os.name == 'nt', 'needs the Windows file-sharing API')
    def test_all_locked_is_an_error(self):
        files = se.session_files(os.path.join(self.root, 'Profile 2'))
        with exclusive_lock(self.new), exclusive_lock(self.old):
            with self.assertRaises(conv.SessionError):
                se.pick_file(files)


if __name__ == '__main__':
    unittest.main()
