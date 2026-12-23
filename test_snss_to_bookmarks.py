"""Tests for snss_to_bookmarks.py using synthetic SNSS data (no real browsing data).

Run:  py -3 -m unittest test_snss_to_bookmarks -v   (from this folder)
"""
import os
import struct
import tempfile
import unittest

import snss_to_bookmarks as s


def cmd(cid, payload):
    return struct.pack('<H', len(payload) + 1) + bytes([cid]) + payload


def nav(tab_id, idx, url, title):
    ub = url.encode('utf-8')
    tb = title.encode('utf-16le')
    body = struct.pack('<ii', tab_id, idx)
    body += struct.pack('<i', len(ub)) + ub + b'\x00' * (-len(ub) % 4)
    body += struct.pack('<i', len(title)) + tb + b'\x00' * (-len(tb) % 4)
    return cmd(6, struct.pack('<i', len(body)) + body)


def session_bytes(*cmds):
    return b'SNSS' + struct.pack('<i', 3) + b''.join(cmds)


class ConvertTests(unittest.TestCase):
    def write(self, data):
        fd, path = tempfile.mkstemp(suffix='.snss')
        os.close(fd)
        with open(path, 'wb') as fh:
            fh.write(data)
        self.addCleanup(os.remove, path)
        return path

    def sample(self):
        return session_bytes(
            cmd(0, struct.pack('<ii', 10, 1)),   # tab 1 -> window 10
            cmd(0, struct.pack('<ii', 10, 2)),   # tab 2 -> window 10
            cmd(0, struct.pack('<ii', 20, 3)),   # tab 3 -> window 20
            cmd(0, struct.pack('<ii', 20, 4)),   # tab 4 -> window 20 (closed)
            cmd(2, struct.pack('<ii', 1, 1)),    # tab 1 is second in window
            cmd(2, struct.pack('<ii', 2, 0)),    # tab 2 is first in window
            nav(1, 0, 'https://one.example/a?x=1&y=2', 'One & <b>'),
            nav(2, 0, 'https://two.example/', 'Two'),
            nav(3, 0, 'chrome://settings/', 'Settings'),
            nav(3, 1, 'https://three.example/', 'Three'),
            nav(4, 0, 'https://four.example/', 'Four'),
            cmd(7, struct.pack('<ii', 3, 1)),    # tab 3 selected nav 1
            cmd(12, struct.pack('<i', 2) + b'\x01'),  # tab 2 pinned
            cmd(16, struct.pack('<iq', 4, 0)))   # tab 4 closed

    def test_windows_order_filter_and_pinned(self):
        state = s.load_session(self.write(self.sample()))
        wins, stats = s.build_windows(state, False, {'http', 'https'}, 1)
        self.assertEqual(stats['windows'], 2)
        self.assertEqual(stats['tabs'], 3)
        self.assertEqual(stats['skipped_closed'], 1)
        self.assertEqual([t['title'] for t in wins[0]], ['Two', 'One & <b>'])
        self.assertTrue(wins[0][0]['pinned'])
        self.assertEqual(wins[1][0]['url'], 'https://three.example/')

    def test_include_closed_and_scheme_filter(self):
        state = s.load_session(self.write(self.sample()))
        _, stats = s.build_windows(state, True, {'http', 'https'}, 1)
        self.assertEqual(stats['tabs'], 4)
        _, stats = s.build_windows(state, False, {'chrome'}, 1)
        self.assertEqual(stats['tabs'], 0)

    def test_min_tabs_skips_small_windows(self):
        state = s.load_session(self.write(self.sample()))
        wins, stats = s.build_windows(state, False, {'https'}, 2)
        self.assertEqual(len(wins), 1)
        self.assertEqual(stats['skipped_small_windows'], 1)

    def test_html_is_escaped_and_structured(self):
        state = s.load_session(self.write(self.sample()))
        wins, _ = s.build_windows(state, False, {'https'}, 1)
        text = s.render_bookmarks(wins, 'Session <x>', 1700000000)
        self.assertIn('NETSCAPE-Bookmark-file-1', text)
        self.assertIn('x=1&amp;y=2', text)
        self.assertIn('One &amp; &lt;b&gt;', text)
        self.assertIn('Session &lt;x&gt;', text)
        self.assertIn('[pinned] Two', text)
        self.assertEqual(text.count('<H3'), 3)  # root + 2 windows

    def test_rejects_non_snss_and_truncated(self):
        with self.assertRaises(s.SessionError):
            s.load_session(self.write(b'not a session file'))
        data = self.sample()
        state = s.load_session(self.write(data[:-3]))  # damaged tail
        self.assertGreaterEqual(len(state['navs']), 3)

    def test_refuses_overwrite_and_same_path(self):
        path = self.write(self.sample())
        out = path + '.html'
        self.addCleanup(lambda: os.path.exists(out) and os.remove(out))
        self.assertEqual(s.main([path, '-o', out]), 0)
        self.assertEqual(s.main([path, '-o', out]), 2)       # exists
        self.assertEqual(s.main([path, '-o', out, '--force']), 0)
        self.assertEqual(s.main([path, '-o', path]), 2)      # same as input


if __name__ == '__main__':
    unittest.main()
