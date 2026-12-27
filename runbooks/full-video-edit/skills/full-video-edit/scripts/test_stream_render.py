#!/usr/bin/env python3
"""Tests for stream_render.py. They make small synthetic clips with the system FFmpeg.

Run: python3 -B test_stream_render.py   (needs numpy and Pillow on PYTHONPATH)
"""
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest import mock

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stream_render as sr  # noqa: E402


def run(*args):
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-y', *args], check=True)


def seek_frame(path, seconds):
    """The one-frame seek compositor builds use (the same argv as build.sample)."""
    data = subprocess.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-threads', '2', '-filter_threads', '2',
        '-ss', f'{seconds:.6f}', '-i', str(path), '-map', '0:v:0', '-an', '-frames:v', '1',
        '-f', 'image2pipe', '-c:v', 'png', '-pix_fmt', 'rgb24', '-threads:v', '1', '-'])
    if not data:
        raise ValueError(f'No frame from {Path(path).name} at {seconds:.6f}s')
    return Image.open(io.BytesIO(data)).convert('RGB')


class Media(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        # 30 fps H.264 with B-frames and a 1/15360 time base, like the motion graphics.
        cls.cfr = d / 'cfr.mp4'
        run('-f', 'lavfi', '-i', 'testsrc2=s=160x96:r=30:d=4', '-c:v', 'libx264', '-bf', '2',
            '-g', '30', '-pix_fmt', 'yuv420p', str(cls.cfr))
        # Variable frame rate in a 1/600 time base, like phone footage.
        cls.vfr = d / 'vfr.mov'
        run('-f', 'lavfi', '-i', 'testsrc2=s=160x96:r=30:d=4',
            '-vf', "setpts='(N/30+0.004*sin(N))/TB'", '-fps_mode', 'passthrough', '-c:v', 'libx264',
            '-bf', '2', '-g', '28', '-video_track_timescale', '600', '-pix_fmt', 'yuv420p', str(cls.vfr))
        # 23.976 fps, like a downloaded reference.
        cls.ntsc = d / 'ntsc.mp4'
        run('-f', 'lavfi', '-i', 'testsrc2=s=160x96:r=24000/1001:d=4', '-c:v', 'libx264', '-bf', '1',
            '-pix_fmt', 'yuv420p', str(cls.ntsc))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


class SeekRule(Media):
    def times(self, path):
        ticks, tb, _ = sr.frame_times(path)
        pts = [t * tb for t in ticks]
        out = [0.0, 0.5, 1.0, 2 / 30, 5 / 30, 37 / 30, 1.2 * 7 / 30, 45.84 % 3, 2.9999]
        out += [float(p) for p in pts[3:60:7]]
        out += [float(p) - 0.0004 for p in pts[4:60:9]]
        out += [float(p) + 0.0000004 for p in pts[5:60:11]]
        return out

    def check(self, path):
        frames = subprocess.check_output([
            'ffmpeg', '-nostdin', '-v', 'quiet', '-i', str(path), '-map', '0:v:0',
            '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])
        n = 160 * 96 * 3
        # A passthrough pipe neither drops nor repeats frames: one frame per packet.
        self.assertEqual(len(frames) // n, len(sr.frame_times(path)[0]))
        for t in self.times(path):
            index = sr.seek_index(sr.frame_times(path), f'{t:.6f}')
            want = seek_frame(path, t).tobytes()
            self.assertIsNotNone(index, t)
            self.assertEqual(frames[index * n:(index + 1) * n], want, f'{path.name} t={t:.6f}')

    def test_cfr_with_b_frames(self):
        self.check(self.cfr)

    def test_vfr_600_timebase(self):
        self.check(self.vfr)

    def test_23976(self):
        self.check(self.ntsc)

    def test_past_the_end_is_none_like_ffmpeg(self):
        self.assertIsNone(sr.seek_index(sr.frame_times(self.cfr), '4.500000'))
        with self.assertRaises(ValueError):
            seek_frame(self.cfr, 4.5)

    def test_rescale_rounds_half_away_from_zero(self):
        self.assertEqual(sr._rescale(5, 1, 2), 3)
        self.assertEqual(sr._rescale(-5, 1, 2), -3)
        self.assertEqual(sr._rescale(66667, 15360, 1_000_000), 1024)

    def test_microseconds(self):
        self.assertEqual(sr._microseconds('45.840000'), 45_840_000)
        self.assertEqual(sr._microseconds('0.066667'), 66_667)


class ForwardBuffer(unittest.TestCase):
    def reader(self, data):
        stream = io.BytesIO(data)
        times = (list(range(8)), sr.Fraction(1, 1), 0)
        with mock.patch.object(sr, 'frame_times', return_value=times):
            reader = sr.ForwardReader('fixture', None, (2, 1))
        reader.proc, reader.index = SimpleNamespace(stdout=stream), -1
        return reader

    def test_only_materializes_requested_frames_and_keeps_results_independent(self):
        raw = bytes(range(30))
        reader = self.reader(raw)
        with mock.patch.object(Image, 'frombytes', wraps=Image.frombytes) as unpack:
            a = reader.get(0)
            b = reader.get(4)
            self.assertEqual(unpack.call_count, 2)
            self.assertEqual(a.tobytes(), raw[:6])
            self.assertEqual(b.tobytes(), raw[-6:])
            b.paste((255, 0, 0), (0, 0, 2, 1))
            self.assertEqual(reader.get(4).tobytes(), raw[-6:])

    def test_truncated_refill_never_exposes_partial_pixels_as_an_old_frame(self):
        reader = self.reader(bytes(range(9)))
        original = reader.get(0)
        with self.assertRaisesRegex(ValueError, 'stream ended at frame 1'):
            reader.get(1)
        self.assertIsNone(reader.frame)
        self.assertEqual(original.tobytes(), bytes(range(6)))


class ForwardDecode(Media):
    def setUp(self):
        sr.STATE.clear()
        sr.close_readers()
        sr.ORIGINAL['sample'] = lambda path, seconds, vf=None: seek_frame(path, seconds)
        self.calls = 0

        def counted(path, seconds, vf=None):
            image = seek_frame(path, seconds)   # capture_command stops inside; that is not a seek
            self.calls += 1
            return image
        self.counted = counted

    def tearDown(self):
        sr.close_readers()
        sr.STATE.clear()

    def test_same_frames_as_seeks_forward_repeat_back_and_jump(self):
        times = [0.2 + i * 1.2 / 30 for i in range(30)] + [1.0, 1.0, 0.3, 0.31, 3.5, 3.6, 0.0]
        for path in (self.cfr, self.vfr, self.ntsc):
            sr.STATE.clear()
            for t in times:
                got = sr.decode(('sample', str(path), None), self.counted, (path, t, None), {}, cache=False)
                self.assertEqual(got.tobytes(), seek_frame(path, t).tobytes(), f'{path.name} {t}')
            sr.close_readers()

    def test_only_the_first_request_seeks(self):
        for i in range(20):
            sr.decode(('sample', str(self.cfr), None), self.counted, (self.cfr, i / 30, None), {}, cache=False)
        self.assertEqual(self.calls, 1)

    def test_in_place_overlay_cannot_change_a_repeat_or_force_seeks(self):
        key = ('sample', str(self.cfr), None)

        def get(t):
            return sr.decode(key, self.counted, (self.cfr, t, None), {}, cache=False)

        image = get(1.0)
        raw = image.tobytes()
        image.paste((1, 2, 3), (0, 0, 50, 30))
        self.assertNotEqual(image.tobytes(), raw)
        self.assertEqual(get(1.0).tobytes(), raw)
        self.assertEqual(get(1.1).tobytes(), seek_frame(self.cfr, 1.1).tobytes())
        self.assertEqual(self.calls, 1)
        self.assertEqual(sr.STATE[key][0], 'stream')

    def test_stream_that_differs_falls_back_to_seeks(self):
        key = ('sample', str(self.cfr), None)
        first = sr.decode(key, self.counted, (self.cfr, 1.0, None), {}, cache=False)
        # Corrupt what the first seek returned, so the stream cannot reproduce it.
        state = list(sr.STATE[key])
        state[4] = Image.new('RGB', first.size, (1, 2, 3))
        sr.STATE[key] = tuple(state)
        sr.decode(key, self.counted, (self.cfr, 1.1, None), {}, cache=False)
        self.assertEqual(sr.STATE[key], ('seek',))

    def test_unrecognised_command_keeps_the_original(self):
        def other(path, seconds, vf=None):
            subprocess.check_output(['ffprobe', '-v', 'error', str(path)])
            return Image.new('RGB', (2, 2))
        key = ('sample', 'x', None)
        sr.decode(key, other, (self.cfr, 0.5, None), {}, cache=False)
        self.assertEqual(sr.STATE[key], ('seek',))

    def test_disk_cache_serves_a_second_run_without_ffmpeg(self):
        with tempfile.TemporaryDirectory() as root:
            sr.CACHE_ROOT = Path(root)
            try:
                key = ('grade', str(self.vfr), 'x', (160, 96))
                times = [0.5 + i / 30 for i in range(12)]
                first = [sr.decode(key, self.counted, (self.vfr, t, None), {}, cache=True).tobytes() for t in times]
                sr.close_readers()
                sr.STATE.clear()
                before = self.calls
                sr._PTS.clear()  # no in-memory timestamp table survives a fresh process
                real_popen = subprocess.Popen
                subprocess.Popen = None  # any decode now would fail
                try:
                    second = [sr.decode(key, self.counted, (self.vfr, t, None), {}, cache=True).tobytes()
                              for t in times[1:]]
                finally:
                    subprocess.Popen = real_popen
                self.assertEqual(first[1:], second)
                self.assertEqual(self.calls, before)
            finally:
                sr.CACHE_ROOT = None


class TimestampIndex(unittest.TestCase):
    def test_one_probe_with_reordered_packets_side_data_and_negative_start(self):
        probe = (b'packet|pts=100|side_data|\npacket|pts=N/A\npacket|pts=0\npacket|pts=-2\n'
                 b'stream|time_base=1/600|side_data|\nformat|start_time=-0.200001\n')
        with mock.patch.object(sr, '_PTS', {}), mock.patch.object(subprocess, 'check_output', return_value=probe) as call:
            times = sr.frame_times('test.mov')
            self.assertEqual(times, ([-2, 0, 100], sr.Fraction(1, 600), -200001))
            self.assertIs(sr.frame_times('test.mov'), times)
            call.assert_called_once()

    def test_damaged_legacy_or_stale_index_requires_verification(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sr, 'ffmpeg_version', return_value='fixture'):
            source = Path(d) / 'clip.mp4'
            source.write_bytes(b'fixture')
            def cache():
                return sr.FrameCache(d, source, ['ffmpeg'])
            size, times = (160, 96), ([0, 1, 5], sr.Fraction(1, 600), -1)
            writer = cache()
            writer.mark_verified(size, times)
            fresh = cache()
            self.assertEqual(fresh.verified_size(), size)
            self.assertEqual(fresh.times, times)
            with mock.patch.object(sr, '_probe_identity', return_value='other build'):
                self.assertIsNone(cache().verified_size())
            record = writer.dir / 'verified.json'
            meta = json.loads(record.read_text())
            meta['index'][0][1] += 1
            for raw in (json.dumps(meta), '{"size":[160,96]}', 'partial', 'null'):
                record.write_text(raw)
                self.assertIsNone(cache().verified_size())


class Commands(unittest.TestCase):
    def test_forward_command_from_one_frame_seek(self):
        argv = ['ffmpeg', '-nostdin', '-ss', '1.500000', '-i', 'x.mp4', '-map', '0:v:0', '-an',
                '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-pix_fmt', 'rgb24', '-threads:v', '1', '-']
        command, template = sr.forward_command(argv)
        self.assertEqual(command('2.000000'), ['ffmpeg', '-nostdin', '-ss', '2.000000', '-i', 'x.mp4', '-map',
                                               '0:v:0', '-an', '-fps_mode', 'passthrough', '-f', 'rawvideo',
                                               '-pix_fmt', 'rgb24', '-'])
        self.assertIn('<ss>', template)

    def test_forward_command_refuses_other_shapes(self):
        self.assertIsNone(sr.forward_command(['ffmpeg', '-i', 'x', '-frames:v', '1', '-f', 'image2pipe', '-']))
        self.assertIsNone(sr.forward_command(['ffmpeg', '-ss', '1', '-i', 'x', '-frames:v', '1', '-f',
                                              'image2pipe', '-pix_fmt', 'rgba', '-']))
        self.assertIsNone(sr.forward_command(['ffprobe', '-ss', '1', '-i', 'x', '-']))

    def test_capture_runs_nothing(self):
        def fn(path, seconds):
            return subprocess.check_output(['ffmpeg', '-ss', f'{seconds:.6f}', '-i', path])
        self.assertEqual(sr.capture_command(fn, 'a.mp4', 1), ['ffmpeg', '-ss', '1.000000', '-i', 'a.mp4'])


FACE_MODULE = '''
import subprocess
from PIL import Image

def _filter_graph(width, height):
    distance = 'sqrt(((X+0.5)/W-0.535)^2/0.245^2+((Y+0.5)/H-0.34)^2/0.56^2)'
    ramp = f'st(0,clip(({distance}-0.42)/0.56,0,1));round(255*ld(0)^2*(3-2*ld(0)))'
    return (
        "[0:v]format=gbrp,split=2[base][copy];"
        "[copy]lutrgb=r='round(val*0.820000)':g='round(val*0.820000)':"
        "b='round(val*0.820000)'[dim];"
        "nullsrc=s=192x108,trim=end_frame=1,format=gray,"
        f"geq=lum='{ramp}',scale={width}:{height}:flags=bilinear:"
        "in_range=pc:out_range=pc,format=gbrp[room];"
        "[base][dim][room]maskedmerge,format=rgb24"
    )

def apply_face_separation(image):
    width, height = image.size
    data = subprocess.check_output([
        'ffmpeg', '-nostdin', '-v', 'error', '-f', 'rawvideo', '-pixel_format', 'rgb24',
        '-video_size', f'{width}x{height}', '-i', 'pipe:0', '-filter_complex', _filter_graph(width, height),
        '-frames:v', '1', '-c:v', 'rawvideo', '-f', 'rawvideo', 'pipe:1'], input=image.tobytes())
    return Image.frombytes('RGB', (width, height), data)
'''


class FaceSeparation(unittest.TestCase):
    def test_every_8bit_base_and_mask_matches_maskedmerge_rounding(self):
        # Each column is a different base level and each row a different mask weight.
        base = np.tile(np.arange(256, dtype=np.int32), (256, 1))
        weight = base.T
        lut = np.arange(255, -1, -1, dtype=np.int32)
        expected = (base * (255 - weight) + lut[base] * weight + 127) // 255
        image = Image.fromarray(base.astype(np.uint8)).convert('RGB')
        original = image.tobytes()
        fast = sr.FastFaceSeparation(None)
        fast.tables[image.size] = (lut.tolist() * 3, Image.fromarray(weight.astype(np.uint8)))
        self.assertEqual(fast(image).tobytes(), Image.fromarray(expected.astype(np.uint8)).convert('RGB').tobytes())
        self.assertEqual(image.tobytes(), original)

    def test_pillow_path_is_byte_identical_to_ffmpeg(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'face_fixture.py').write_text(FACE_MODULE)
            sys.path.insert(0, d)
            try:
                import face_fixture
                fast = sr.FastFaceSeparation(face_fixture)
                rng = np.random.default_rng(3)
                ramp = np.tile(np.arange(256, dtype=np.uint8), (608, 5))[:, :1080]
                images = [Image.fromarray(rng.integers(0, 256, (608, 1080, 3), dtype=np.uint8), 'RGB'),
                          Image.fromarray(np.dstack([ramp, ramp[::-1], 255 - ramp]), 'RGB'),
                          Image.new('RGB', (1080, 608), (255, 255, 255)),
                          Image.fromarray(rng.integers(0, 256, (120, 200, 3), dtype=np.uint8), 'RGB')]
                for im in images:
                    self.assertEqual(fast(im).tobytes(), face_fixture.apply_face_separation(im).tobytes())
            finally:
                sys.path.remove(d)
                sys.modules.pop('face_fixture', None)


class CacheFiles(unittest.TestCase):
    def entry(self, root, n):
        key = json.dumps([str(n), 1000, n, ['ffmpeg'], 'fixture'])
        d = root / hashlib.sha256(key.encode()).hexdigest()[:24]
        d.mkdir()
        (d / 'key.json').write_text(key)
        (d / 'verified.json').write_text('{"size":[10,10]}')
        (d / '000000.zst').write_bytes(b'x' * 1000)
        for f in d.iterdir():
            os.utime(f, (1000 + n, 1000 + n))
        return d

    def test_prune_drops_least_recent_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, mid, new = [self.entry(root, n) for n in range(3)]
            sr.prune_cache(root, sum(f.stat().st_size for d in (mid, new) for f in d.iterdir()))
            self.assertEqual(set(root.iterdir()), {mid, new})
            sr.prune_cache(root, 0)
            self.assertEqual(list(root.iterdir()), [])

    def test_prune_skips_foreign_linked_changed_and_in_progress_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'cache'
            root.mkdir()
            foreign = root / 'unrelated'
            foreign.mkdir()
            (foreign / 'keep').write_text('untouched')
            (root / ('a' * 24)).symlink_to(foreign, target_is_directory=True)
            bad, busy, linked, mixed, missing = [self.entry(root, n) for n in range(5)]
            (bad / 'key.json').write_text('wrong key')
            (busy / '000001.77.tmp').write_bytes(b'partial')
            (linked / '000001.zst').symlink_to(foreign / 'keep')
            (mixed / 'notes').write_text('not cached')
            (missing / 'key.json').unlink()
            def contents():
                return {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
            before = contents()
            sr.prune_cache(root, 0)
            self.assertEqual(contents(), before)
            self.assertTrue((root / ('a' * 24)).is_symlink())

    def test_prune_rechecks_a_cache_entry_before_removing_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = self.entry(root, 0)
            real = sr._cache_entry

            def changed(fd, name, evict=None):
                if evict is not None:
                    (entry / '000001.zst').write_bytes(b'new frame')
                return real(fd, name, evict)

            with mock.patch.object(sr, '_cache_entry', changed):
                sr.prune_cache(root, 0)
            self.assertEqual((entry / '000001.zst').read_bytes(), b'new frame')


BUILD = '''
import io, subprocess
from pathlib import Path
from PIL import Image
W, H, FPS = 64, 48, 30
CLIPS = {clips!r}

def sample(path, seconds, vf=None):
    args = ['ffmpeg','-nostdin','-v','error','-threads','2','-filter_threads','2',
            '-ss',f'{{seconds:.6f}}','-i',str(path),'-map','0:v:0','-an','-frames:v','1']
    data = subprocess.check_output(args + ['-f','image2pipe','-c:v','png','-pix_fmt','rgb24','-threads:v','1','-'])
    if not data:
        raise ValueError('No frame')
    return Image.open(io.BytesIO(data)).convert('RGB')

def make_timeline():
    return {{'frames': 70, 'lines': [{{'frames': [0, 33]}}, {{'frames': [33, 70]}}]}}

def compose(tl, f):
    im = Image.new('RGB', (W, H), (0, 0, 0))
    a = sample(Path(CLIPS[0]), 0.3 + f * 1.2 / FPS).resize((32, 48))
    b = sample(Path(CLIPS[f % 2 + 1]), f / FPS if f < 50 else 1.0).resize((32, 48))
    im.paste(a, (0, 0)); im.paste(b, (32, 0))
    return im
'''


class HashTransport(unittest.TestCase):
    def test_only_requested_samples_cross_the_worker_boundary(self):
        def compose(tl, frame):
            return Image.new('RGB', (10, 8), (frame, 2, 3))

        build = SimpleNamespace(compose=compose, W=10, H=8)
        raw = {f: compose(None, f).tobytes() for f in range(7, 11)}
        expected = [f'{f} {hashlib.md5(data).hexdigest()}\n' for f, data in raw.items()]
        with mock.patch.object(sr, 'build', build), mock.patch.object(sr, '_zstd', side_effect=AssertionError):
            for picks in (set(), {6, 8, 10, 11}, set(raw)):
                start, lines, samples = sr.render_chunk((7, 11), picks)
                self.assertEqual(start, 7)
                self.assertEqual(lines, expected)
                self.assertEqual(samples, {f: raw[f] for f in picks & raw.keys()})


class Verification(unittest.TestCase):
    def test_ready_samples_are_checked_before_the_tail_finishes_and_exactly_once(self):
        frames = {i: bytes([i, 2, 3]) for i in range(4)}
        checked = []
        checking = Event()

        def verify(samples):
            self.assertEqual(samples, {f: frames[f] for f in samples})
            checked.extend(samples)
            if 0 in samples:
                checking.set()
            return len(samples)

        def submit(fn, args):
            (f, _), picks = args

            def get():
                if f == 3:
                    self.assertTrue(checking.wait(5), 'verification did not start while the tail was pending')
                return f, [f'{f} hash\n'], {f: frames[f]} if f in picks else {}

            return SimpleNamespace(get=get)

        args = SimpleNamespace(workers=2, chunk=1, verify=4, hash=True)
        ctx = mock.MagicMock()
        ctx.Pool.return_value.__enter__.return_value.apply_async.side_effect = submit
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sr, 'get_context', return_value=ctx), \
                mock.patch.multiple(sr, TL={}, CACHE_ROOT=None, verify=verify), \
                mock.patch.object(sr, 'use_fast_paths'):
            digest = Path(d) / 'frames.md5'
            _, count = sr.render(args, 0, 4, digest)
            self.assertEqual(digest.read_text(), ''.join(f'{f} hash\n' for f in frames))
        self.assertEqual(count, 4)
        self.assertEqual(checked, [0, 1, 2, 3])

    def test_recheck_uses_originals_and_restores_checked_paths_even_on_failure(self):
        fast = {'sample': object(), 'grade_frame': object(), 'apply_face_separation': object()}
        original = {'sample': object(), 'grade': object(), 'face': object()}
        build = SimpleNamespace(**fast)
        checked = []
        def compose(tl, f):
            self.assertIs(build.sample, original['sample'])
            self.assertIs(build.grade_frame, original['grade'])
            self.assertIs(build.apply_face_separation, original['face'])
            checked.append(f)
            return Image.new('RGB', (1, 1), (f, 0, 0))
        build.compose = compose
        with mock.patch.object(sr, 'build', build), mock.patch.object(sr, 'ORIGINAL', original), \
                mock.patch.object(sr, 'use_fast_paths', side_effect=AssertionError('duplicate setup')):
            self.assertEqual(sr.verify({}), 0)
            self.assertEqual(sr.verify({3: bytes([3, 0, 0]), 1: bytes([1, 0, 0])}), 2)
            with self.assertRaisesRegex(SystemExit, 'frame 2 differs'):
                sr.verify({2: b'wrong'})
            self.assertEqual(checked, [1, 3, 2])
            for name, fn in fast.items():
                self.assertIs(getattr(build, name), fn)


class Publication(unittest.TestCase):
    def invoke(self, target, *options):
        argv = ['stream_render.py', '.', '--hash', str(target), '--no-cache', *options]
        with mock.patch.object(sys, 'argv', argv), mock.patch.object(sr, 'load'), \
                mock.patch.object(sr, 'TL', {'frames': 8}), mock.patch.object(sr, 'CACHE_ROOT'), \
                mock.patch.object(sys, 'stderr', io.StringIO()):
            sr.main()

    def test_never_overwrites_a_hash_or_a_dangling_link(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sr, 'render') as render:
            dest = Path(d) / 'frames.md5'
            dest.write_bytes(b'keep')
            with self.assertRaises(SystemExit):
                self.invoke(dest)
            self.assertEqual(dest.read_bytes(), b'keep')
            link = Path(d) / 'link'
            link.symlink_to(Path(d) / 'absent')
            with self.assertRaises(SystemExit):
                self.invoke(link)
            self.assertTrue(link.is_symlink())
            self.assertFalse(link.exists())
            render.assert_not_called()

    def test_racing_writer_wins_without_leaving_staging_files(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / 'frames.md5'
            def race(args, a, b, staged):
                staged.write_bytes(b'new')
                self.assertFalse(dest.exists())
                dest.write_bytes(b'keep')
                return 1, 4
            with mock.patch.object(sr, 'render', race), self.assertRaises(FileExistsError):
                self.invoke(dest)
            self.assertEqual(dest.read_bytes(), b'keep')
            self.assertEqual(list(Path(d).iterdir()), [dest])

    def test_rejects_invalid_ranges_and_chunk_sizes_before_render(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sr, 'render') as render:
            for flag, value in [('--frames', '8:8'), ('--frames', '0:9'), ('--frames', '-1:2'),
                                ('--frames', ''), ('--chunk', '-1'), ('--workers', '0'), ('--verify', '-1')]:
                with self.subTest(value=value), self.assertRaises(SystemExit):
                    self.invoke(Path(d) / 'out.md5', flag, value)
            render.assert_not_called()
            self.assertFalse(list(Path(d).iterdir()))

    def test_success_drains_pool_before_automatic_termination(self):
        args = SimpleNamespace(workers=2, chunk=1, verify=0, hash=True)
        ctx = mock.MagicMock()
        pool = ctx.Pool.return_value.__enter__.return_value
        pool.apply_async.return_value.get.return_value = (0, ['hash'], {})
        with mock.patch.object(sr, 'get_context', return_value=ctx), mock.patch.object(sr, 'TL', {}), \
                mock.patch.object(sr, 'CACHE_ROOT', None), mock.patch.object(sr, 'use_fast_paths'), \
                mock.patch.object(sr, 'verify', return_value=0):
            sr.render(args, 0, 1, mock.Mock())
        self.assertEqual(pool.method_calls[-2:], [mock.call.close(), mock.call.join()])

    def test_verification_failure_publishes_neither_video_nor_hash(self):
        with tempfile.TemporaryDirectory() as d:
            build = Path(d, 'build.py')
            build.write_text('''import os
from PIL import Image
W, H, FPS = 64, 48, 30
parent = os.getpid()
def make_timeline(): return {'frames': 4}
def sample(*args): raise AssertionError
def compose(tl, frame): return Image.new('RGB', (W, H), (int(os.getpid() == parent), 0, 0))
''')
            for flag, name in [('--hash', 'check.md5'), ('--out', 'check.mp4')]:
                r = subprocess.run([sys.executable, '-B', HERE / 'stream_render.py', d, flag, Path(d, name),
                                    '--workers', '1', '--verify', '4', '--no-cache'], capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('differs from the per-frame compose()', r.stderr)
                self.assertEqual(list(Path(d).iterdir()), [build])


class EndToEnd(Media):
    def test_hash_mode_matches_per_frame_compose(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'build.py').write_text(BUILD.format(clips=[str(self.vfr), str(self.cfr), str(self.ntsc)]))
            out = d / 'frames.md5'
            r = subprocess.run([sys.executable, '-B', str(HERE / 'stream_render.py'), str(d), '--hash', str(out),
                                '--workers', '3', '--chunk', '10', '--verify', '3', '--no-cache'],
                               check=True, capture_output=True)
            self.assertNotIn(b'SystemExit: 143', r.stderr)
            sys.path.insert(0, str(d))
            try:
                import build as fake
                want = [f'{f} {hashlib.md5(fake.compose(None, f).tobytes()).hexdigest()}' for f in range(70)]
            finally:
                sys.path.remove(str(d))
                sys.modules.pop('build', None)
            self.assertEqual(out.read_text().split('\n')[:-1], want)

    def test_out_writes_a_complete_h264_file(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'build.py').write_text(BUILD.format(clips=[str(self.vfr), str(self.cfr), str(self.ntsc)]))
            out = d / 'picture.mp4'
            subprocess.run([sys.executable, '-B', str(HERE / 'stream_render.py'), str(d), '--out', str(out),
                            '--workers', '2', '--verify', '1', '--no-cache'], check=True, capture_output=True)
            probe = subprocess.check_output(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0',
                                             '-show_entries', 'stream=codec_name,width,height,nb_read_frames,color_space',
                                             '-of', 'csv=p=0', str(out)]).decode().strip()
            self.assertEqual(probe, 'h264,64,48,bt709,70')

    def test_refuses_to_overwrite_an_export(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / 'build.py').write_text(BUILD.format(clips=[str(self.cfr)] * 3))
            (d / 'out.mp4').write_bytes(b'keep')
            r = subprocess.run([sys.executable, '-B', str(HERE / 'stream_render.py'), str(d), '--out',
                                str(d / 'out.mp4')], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual((d / 'out.mp4').read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()
