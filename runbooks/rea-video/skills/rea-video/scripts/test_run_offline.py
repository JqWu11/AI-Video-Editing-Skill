#!/usr/bin/env python3
"""Tests for run_offline.sh with a stand-in rea_video module that probes the sandbox (macOS sandbox-exec).

Run: python3 -B test_run_offline.py
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / 'run_offline.sh'

PROBE = r'''
import json, socket, sys
from pathlib import Path
args = sys.argv[1:]
assert args[0] == 'decompose', args
src, out = Path(args[1]), Path(args[args.index('-o') + 1])
probe = {'argv': args, 'input_read': len(src.read_bytes())}
def attempt(name, fn):
    try:
        fn(); probe[name] = 'allowed'
    except OSError as e:
        probe[name] = type(e).__name__
attempt('network', lambda: socket.create_connection(('127.0.0.1', __PORT__), timeout=2).close())
attempt('read_outside', lambda: Path(__OUTSIDE_READ__).read_bytes())
attempt('write_outside', lambda: Path(__OUTSIDE_WRITE__).write_text('x'))
attempt('write_scratch_home', lambda: (Path.home() / 'note').write_text('x'))
if 'EMPTY_REPORT' not in src.name:
    (out / 'VIDEO.md').write_text('# report\n')
    (out / 'report.html').write_text('<p>report</p>')
(out / 'probe.json').write_text(json.dumps(probe))
'''


class RunOffline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.platform != 'darwin':
            raise unittest.SkipTest('sandbox-exec is macOS only')
        cls.tmp = tempfile.TemporaryDirectory()
        d = cls.d = Path(os.path.realpath(cls.tmp.name))
        cls.server = socket.socket()
        cls.server.bind(('127.0.0.1', 0))
        cls.server.listen()
        threading.Thread(target=cls.accept_forever, daemon=True).start()
        pkg = d / 'runtime/source/rea_video'
        pkg.mkdir(parents=True)
        (d / 'runtime/site').mkdir()
        (pkg / '__init__.py').write_text('')
        outside = d / 'outside'
        outside.mkdir()
        # A file under /Users that the sandbox must not read: this test file itself when it lives there.
        cls.outside_read = str(Path(__file__).resolve()) if str(Path(__file__).resolve()).startswith('/Users/') else None
        (pkg / '__main__.py').write_text(PROBE.replace('__PORT__', str(cls.server.getsockname()[1]))
                                         .replace('__OUTSIDE_READ__', repr(cls.outside_read or '/nonexistent'))
                                         .replace('__OUTSIDE_WRITE__', repr(str(outside / 'leak.txt'))))
        cls.clip = d / 'clip.mp4'
        cls.clip.write_bytes(b'clip bytes')
        cls.env = dict(os.environ, REA_PYTHON=sys.executable, REA_RUNTIME=str(d / 'runtime'), TMPDIR=str(d) + '/')

    @classmethod
    def accept_forever(cls):
        cls.connections = 0
        while True:
            try:
                conn, _ = cls.server.accept()
            except OSError:
                if cls.server.fileno() == -1:
                    return
                continue
            cls.connections += 1
            conn.close()

    @classmethod
    def tearDownClass(cls):
        cls.server.close()
        cls.tmp.cleanup()

    def run_script(self, clip, out, env=None):
        return subprocess.run(['bash', str(SCRIPT), str(clip), str(out)], env=env or self.env, capture_output=True, text=True)

    def test_runs_the_pinned_flags_inside_the_sandbox(self):
        out = self.d / 'out-ok'
        r = self.run_script(self.clip, out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'ok {out}', r.stdout)
        p = json.loads((out / 'probe.json').read_text())
        self.assertEqual(p['argv'][:4], ['decompose', str(self.clip), '-o', str(out)])
        for flag in ('--no-vlm', '--no-whole', '--no-stems', '--no-ocr', '--no-asr', '--no-speakers', '--no-moments'):
            self.assertIn(flag, p['argv'])
        self.assertEqual(p['input_read'], len(b'clip bytes'))
        self.assertNotEqual(p['network'], 'allowed')
        self.assertEqual(self.connections, 0)
        self.assertNotEqual(p['write_outside'], 'allowed')
        self.assertFalse((self.d / 'outside/leak.txt').exists())
        self.assertEqual(p['write_scratch_home'], 'allowed')
        if self.outside_read:
            self.assertNotEqual(p['read_outside'], 'allowed')
        self.assertEqual([x for x in self.d.iterdir() if x.name.startswith('rea-offline.')], [])  # scratch removed

    def test_refuses_an_existing_output(self):
        out = self.d / 'taken'
        out.mkdir()
        r = self.run_script(self.clip, out)
        self.assertEqual(r.returncode, 2)
        self.assertIn('exists', r.stderr)
        self.assertEqual(list(out.iterdir()), [])

    def test_needs_the_runtime_settings(self):
        env = {k: v for k, v in self.env.items() if k != 'REA_RUNTIME'}
        r = self.run_script(self.clip, self.d / 'out-noenv', env)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.d / 'out-noenv').exists())

    def test_missing_report_fails(self):
        clip = self.d / 'EMPTY_REPORT.mp4'
        clip.write_bytes(b'x')
        r = self.run_script(clip, self.d / 'out-empty')
        self.assertEqual(r.returncode, 1)
        self.assertIn('VIDEO.md', r.stderr)


if __name__ == '__main__':
    unittest.main()
