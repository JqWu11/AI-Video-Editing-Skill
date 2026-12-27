#!/usr/bin/env python3
"""Render a still-compositor build fast, with frames identical to its own compose().

A compositor build (a `build.py` with `compose(timeline, frame)`) decodes every
source frame with its own one-frame FFmpeg seek: `sample(path, seconds)` for
graphics and reels, `grade_frame(source, seconds, chain)` for the graded A-roll,
and, when it has one, `apply_face_separation(image)` through a second FFmpeg
run. That is three FFmpeg launches and three seeks per output frame.

This renderer leaves the build untouched. It replaces those three functions in
the imported module with exact equivalents:

* each source is decoded once, forward, by one long-running FFmpeg pipe, and a
  request for time t returns the frame a seek to t returns: the first frame
  whose presentation time is at or after t (checked bit for bit against real
  seeks before it is trusted);
* FFmpeg computes the face-separation mask and tone curve once per size.
  Pillow composites them with the same integer rounding as maskedmerge.

compose() still decides every layer, timing and branch, so the output frames
are byte-identical to the per-frame path. `--verify N` re-renders N spread-out
frames through the build's original functions and stops on any difference.

The graded A-roll is the costly part (about 0.17 CPU-seconds a frame for the
approved grade). Graded frames are cached, zstd-compressed, under --cache
(default ~/Library/Caches/stream-render, pruned to --cache-max-gb), keyed by the
source file, its size and modification time, the exact FFmpeg command and the
FFmpeg version, so the next render after an edit that keeps the A-roll skips it.
Deleting the cache is always safe.

Usage:
  stream_render.py BUILD_DIR (--out PICTURE.mp4 | --hash FRAMES.md5 | --null)
                   [--workers N] [--chunk N] [--frames A:B] [--verify N]
                   [--cache DIR | --no-cache] [--encoder-threads N]

--out encodes H.264 with the same settings the earlier exports used
(rawvideo rgb24 -> yuv420p BT.709 limited, libx264 medium CRF 18, 3 threads),
picture only; mix and mux the audio as before. --hash writes one md5 per raw
frame and --null encodes to nothing, for checks and benchmarks. Outputs appear
at a new path only after verification succeeds. Only render a deliverable video
when the captain asks for one.
"""
import argparse
import hashlib
import json
import os
import random
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from fractions import Fraction
from functools import lru_cache
from itertools import islice
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from PIL import Image

build = None          # the imported build module
TL = None             # its timeline
ORIGINAL = {}         # the build's own sample, grade_frame, apply_face_separation
READERS = {}          # open forward decoders in this process


# ---------------------------------------------------------------- seek rule

def _microseconds(text):
    """'12.345678' -> 12345678, exactly as FFmpeg parses -ss."""
    whole, _, frac = text.partition('.')
    sign = -1 if whole.startswith('-') else 1
    return sign * (abs(int(whole or '0')) * 1_000_000 + int((frac + '000000')[:6]))


_PTS = {}


def _rescale(value, num, den):
    """value * num / den rounded to nearest, halves away from zero (FFmpeg's av_rescale_q)."""
    q, r = divmod(abs(value) * num, den)
    q += 2 * r >= den
    return q if value >= 0 else -q


def frame_times(path):
    """Sorted presentation timestamps of the first video stream in stream ticks, its time base
    and the container start time in microseconds."""
    key = str(path)
    if key not in _PTS:
        out = subprocess.check_output([
            'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
            'packet=pts:stream=time_base:format=start_time', '-of', 'compact', key])
        ticks, tb, start_us = [], None, 0
        for row in out.splitlines():
            field, _, value = row.partition(b'=')
            value = value.partition(b'|')[0]  # packet or stream side data can follow
            if field == b'packet|pts' and value not in (b'N/A', b''):
                ticks.append(int(value))
            elif field == b'stream|time_base':
                tb = Fraction(value.decode())
            elif field == b'format|start_time' and value not in (b'N/A', b''):
                start_us = _microseconds(value.decode())
        if not tb or not ticks:
            raise ValueError(f'No usable video timestamps for {path}')
        ticks.sort()
        _PTS[key] = (ticks, tb, start_us)
    return _PTS[key]


def seek_index(times, seconds_text):
    """Index of the frame `ffmpeg -ss seconds_text -i file -frames:v 1` returns, or None past the end.

    FFmpeg parses -ss to microseconds, adds the container start time, rescales that
    offset to the stream time base with rounding, and keeps the first frame at or after it.
    """
    ticks, tb, start_us = times
    offset = _rescale(_microseconds(seconds_text) + start_us, tb.denominator, tb.numerator * 1_000_000)
    lo, hi = 0, len(ticks)
    while lo < hi:
        mid = (lo + hi) // 2
        if ticks[mid] < offset:
            lo = mid + 1
        else:
            hi = mid
    return lo if lo < len(ticks) else None


# ---------------------------------------------------------------- forward decoders

class _Captured(Exception):
    pass


def capture_command(fn, *args, **kwargs):
    """The FFmpeg argv a one-frame decode function runs, without running it."""
    real = subprocess.check_output

    def record(argv, *a, **k):
        raise _Captured(list(argv))

    subprocess.check_output = record
    try:
        fn(*args, **kwargs)
    except _Captured as seen:
        return seen.args[0]
    finally:
        subprocess.check_output = real
    raise ValueError(f'{fn.__name__} ran no FFmpeg command')


def forward_command(argv):
    """Turn a one-frame `-ss T ... -frames:v 1 -f image2pipe -c:v png -pix_fmt rgb24 ... -` decode
    into a function of T that streams every frame from T on as raw RGB."""
    argv = list(argv)
    if argv[:1] != ['ffmpeg'] or argv[-1:] != ['-'] or '-ss' not in argv or '-frames:v' not in argv:
        return None
    i = argv.index('-frames:v')
    del argv[i:i + 2]
    try:
        out = next(j for j in range(len(argv) - 1) if argv[j] == '-f' and argv[j + 1] == 'image2pipe')
    except StopIteration:
        return None
    tail = argv[out:]
    if '-pix_fmt' not in tail or tail[tail.index('-pix_fmt') + 1] != 'rgb24':
        return None
    argv = argv[:out] + ['-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    ss = argv.index('-ss') + 1

    def command(seconds_text):
        run = list(argv)
        run[ss] = seconds_text
        return run
    return command, argv[:ss] + ['<ss>'] + argv[ss + 1:]


@lru_cache(maxsize=1)
def ffmpeg_version():
    return subprocess.check_output(['ffmpeg', '-version']).decode().splitlines()[0]


@lru_cache(maxsize=1)
def _probe_identity():
    path = Path(shutil.which('ffprobe') or 'ffprobe').resolve(strict=True)
    info = path.stat()
    return str(path), info.st_size, info.st_mtime_ns


class FrameCache:
    """Decoded frames on disk, zstd-compressed, keyed by source file, its size and time, and the
    exact FFmpeg command. A re-render after an edit that leaves the A-roll alone skips the grade."""

    def __init__(self, root, path, template):
        st = Path(path).stat()
        key = json.dumps([str(Path(path).resolve()), st.st_size, st.st_mtime_ns, template,
                          ffmpeg_version()])
        self.dir = Path(root) / hashlib.sha256(key.encode()).hexdigest()[:24]
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / 'key.json').write_text(key)
        self.size = self.times = None

    def _index_digest(self, size, index):
        # Bind the seek table to this source, decoder command and installed probe.
        data = json.dumps([self.dir.name, _probe_identity(), size, index])
        return hashlib.sha256(data.encode()).hexdigest()

    def verified_size(self):
        """Recover a verified seek table; recheck older, stale or damaged records once."""
        try:
            meta = json.loads((self.dir / 'verified.json').read_text())
            size, index = meta['size'], meta['index']
            if self._index_digest(size, index) != meta['sha256']:
                return None
            ticks, tb, start_us = index
            self.times = ticks, Fraction(tb), start_us
            return tuple(size)
        except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
            return None

    def mark_verified(self, size, times):
        ticks, tb, start_us = times
        index = [ticks, str(tb), start_us]
        tmp = self.dir / f'verified.{os.getpid()}.tmp'
        tmp.write_text(json.dumps({'size': size, 'index': index, 'sha256': self._index_digest(size, index)}))
        os.replace(tmp, self.dir / 'verified.json')
        self.times = times

    def _file(self, index):
        return self.dir / f'{index:06d}.zst'

    def load(self, index):
        try:
            data = _zstd().decompress(self._file(index).read_bytes())
        except Exception:          # missing, partial or corrupt: a cache miss
            return None
        if len(data) != self.size[0] * self.size[1] * 3:
            return None
        return Image.frombytes('RGB', self.size, data)

    def save(self, index, data):
        target = self._file(index)
        if target.exists():
            return
        tmp = target.with_suffix(f'.{os.getpid()}.tmp')
        tmp.write_bytes(_zstd().compress(data, 1))
        os.replace(tmp, target)


def _zstd():
    from compression import zstd
    return zstd


class ForwardReader:
    """One FFmpeg pipe per source, read forward. get(seconds) returns the frame a one-frame
    seek to seconds returns; the first frame of each source is checked against a real seek."""

    JUMP = 150  # frames; a longer forward jump, or any backward one, reopens the pipe

    def __init__(self, path, command, size, cache=None):
        self.path, self.command, self.size = Path(path), command, size
        self.times = cache.times if cache and cache.times else frame_times(self.path)
        self.proc, self.index, self.frame = None, None, None
        self.cache = cache
        if cache:
            cache.size = size

    def _open(self, seconds_text, index):
        self.close()
        # stderr is dropped: closing a pipe early makes FFmpeg report a broken pipe.
        # A stream that ends too soon raises in _read instead.
        self.proc = subprocess.Popen(self.command(seconds_text), stdout=subprocess.PIPE,
                                     stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, bufsize=0)
        self.index, self.frame = index - 1, None

    def _read(self):
        n = self.size[0] * self.size[1] * 3
        # Refill one RGB buffer. An incomplete read must not masquerade as the old frame.
        buf = self.frame if self.frame is not None else bytearray(n)
        self.frame = None
        view, got = memoryview(buf), 0
        while got < n:
            k = self.proc.stdout.readinto(view[got:])
            if not k:
                raise ValueError(f'{self.path.name}: stream ended at frame {self.index + 1}')
            got += k
        self.index += 1
        if self.cache:
            self.cache.save(self.index, buf)
        self.frame = buf

    def get(self, seconds):
        text = f'{seconds:.6f}'
        target = seek_index(self.times, text)
        if target is None:
            raise ValueError(f'No frame from {self.path.name} at {text}s')
        if self.cache and not (self.proc is not None and self.index == target and self.frame is not None):
            hit = self.cache.load(target)
            if hit is not None:
                return hit
        if self.proc is None or target < self.index or target > self.index + self.JUMP \
                or (target == self.index and self.frame is None):
            self._open(text, target)
        while self.index < target:
            self._read()
        # Materialize only the requested frame. frombytes owns its pixels, even on repeats.
        return Image.frombytes('RGB', self.size, self.frame)

    def close(self):
        if self.proc is not None:
            self.proc.stdout.close()
            self.proc.kill()
            self.proc.wait()
            self.proc = None


CACHE_ROOT = None
STATE = {}   # decode key -> how this process decodes it; survives close_readers()


def close_readers():
    for reader in READERS.values():
        reader.close()
    READERS.clear()


def decode(key, original, args, kwargs, cache):
    """Return what original(*args, **kwargs) returns, from a forward stream once one is proven.

    The first request for a source runs the build's own one-frame seek. The second opens a
    stream at the first request's time and must reproduce that frame byte for byte; from then
    on the stream serves every request. A source whose stream ever differs keeps using seeks.
    """
    path, seconds = args[0], args[1]
    st = STATE.get(key)
    if st is None:
        made = forward_command(capture_command(original, *args, **kwargs))
        if made is None:
            STATE[key] = ('seek',)
            return original(*args, **kwargs)
        command, template = made
        store = FrameCache(CACHE_ROOT, path, template) if (cache and CACHE_ROOT) else None
        size = store.verified_size() if store else None
        if size is None:
            image = original(*args, **kwargs)
            STATE[key] = ('first', command, store, seconds, image)
            # The compositor may draw on its copy. Keep the seek reference pristine.
            return image.copy()
        st = STATE[key] = ('stream', command, size, store)
    if st[0] == 'seek':
        return original(*args, **kwargs)
    if st[0] == 'first':
        _, command, store, first_seconds, image = st
        if seconds == first_seconds:
            return image.copy()
        reader = ForwardReader(path, command, image.size, store)
        if reader.get(first_seconds).tobytes() != image.tobytes():
            reader.close()
            STATE[key] = ('seek',)
            print(f'{Path(path).name}: streamed frame differs from a seek; using seeks', flush=True)
            return original(*args, **kwargs)
        if store:
            store.mark_verified(image.size, reader.times)
        STATE[key] = ('stream', command, image.size, store)
        READERS[key] = reader
    if key not in READERS:
        _, command, size, store = STATE[key]
        READERS[key] = ForwardReader(path, command, size, store)
    return READERS[key].get(seconds)


def stream_sample(path, seconds, vf=None):
    """Drop-in for build.sample(path, seconds, vf)."""
    return decode(('sample', str(path), vf), ORIGINAL['sample'], (path, seconds, vf), {}, cache=False)


def stream_grade_frame(source, seconds, chain, *, raster=(1080, 608)):
    """Drop-in for the build's grade_frame(source, seconds, chain, raster=...), cached on disk."""
    return decode(('grade', str(source), chain, tuple(raster)), ORIGINAL['grade'],
                  (source, seconds, chain), {'raster': raster}, cache=True)


# ---------------------------------------------------------------- face separation

class FastFaceSeparation:
    """maskedmerge(base, lutrgb(base), mask) with the mask built once by the build's own graph."""

    def __init__(self, module):
        self.module, self.tables = module, {}

    def _table(self, size):
        if size not in self.tables:
            width, height = size
            graph = self.module._filter_graph(width, height)
            mask = re.search(r'(nullsrc=.*?)\[room\]', graph).group(1)
            factor = re.search(r"lutrgb=r='([^']*)'", graph).group(1)
            raw = subprocess.check_output([
                'ffmpeg', '-nostdin', '-v', 'error', '-filter_complex', mask,
                '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'gbrp', '-'])
            plane = raw[:width * height]
            if len(plane) != width * height or raw != plane * 3:
                raise ValueError('face separation mask is incomplete or differs by channel')
            ramp = bytes(v for v in range(256) for _ in range(3))
            lut = subprocess.check_output([
                'ffmpeg', '-nostdin', '-v', 'error', '-f', 'rawvideo', '-pixel_format', 'rgb24',
                '-video_size', '256x1', '-i', 'pipe:0',
                '-vf', f"format=gbrp,lutrgb=r='{factor}':g='{factor}':b='{factor}',format=rgb24",
                '-frames:v', '1', '-f', 'rawvideo', '-'], input=ramp)
            if len(lut) != len(ramp):
                raise ValueError('incomplete face separation curve')
            # point() takes one 256-entry table per band, not interleaved RGB triples.
            self.tables[size] = ([v for i in range(3) for v in lut[i::3]], Image.frombytes('L', size, plane))
        return self.tables[size]

    def __call__(self, image):
        if image.mode != 'RGB':
            raise ValueError(f'Expected RGB for face separation, got {image.mode}')
        lut, mask = self._table(image.size)
        # Both operations use (base * (255 - mask) + dim * mask + 127) // 255.
        return Image.composite(image.point(lut), image, mask)

    def matches_original(self, images):
        return all(self(im).tobytes() == ORIGINAL['face'](im).tobytes() for im in images)


# ---------------------------------------------------------------- setup and workers

def load(build_dir):
    global build, TL
    sys.path.insert(0, str(build_dir))
    import build as module
    build = module
    TL = build.make_timeline()
    saved = build_dir / 'timeline.json'
    if saved.exists() and json.loads(json.dumps(TL)) != json.loads(saved.read_text()):
        raise SystemExit('timeline drift: make_timeline() differs from timeline.json; run build.py --check first')
    ORIGINAL['sample'] = build.sample
    if hasattr(build, 'grade_frame'):
        ORIGINAL['grade'] = build.grade_frame
    if hasattr(build, 'apply_face_separation'):
        ORIGINAL['face'] = build.apply_face_separation


def use_fast_paths():
    build.sample = stream_sample
    if 'grade' in ORIGINAL:
        build.grade_frame = stream_grade_frame
    if 'face' in ORIGINAL:
        fast = FastFaceSeparation(sys.modules[ORIGINAL['face'].__module__])
        rng = np.random.default_rng(7)
        probes = [Image.fromarray(rng.integers(0, 256, (608, 1080, 3), dtype=np.uint8), 'RGB'),
                  Image.new('RGB', (1080, 608), (255, 255, 255))]
        if fast.matches_original(probes):
            build.apply_face_separation = fast
        else:
            print('face separation: Pillow path differs from FFmpeg; keeping the original', flush=True)


def render_chunk(span, hash_picks=None):
    """Send the encoder compressed frames, or send hashes plus just the exact verification samples."""
    a, b = span
    out, samples = [], {}
    try:
        for f in range(a, b):
            im = build.compose(TL, f)
            if im.size != (build.W, build.H) or im.mode != 'RGB':
                raise ValueError(f'frame {f}: {im.size} {im.mode}')
            data = im.tobytes()
            if hash_picks is None:
                out.append(_zstd().compress(data, 1))
            else:
                out.append(f'{f} {hashlib.md5(data).hexdigest()}\n')
                if f in hash_picks:
                    samples[f] = data
        return a, out, samples
    finally:
        close_readers()


def chunks(a, b, size):
    """Chunks that never straddle a line, so each A-roll pipe reads one take range."""
    cuts = {a, b}
    for line in TL.get('lines', ()):
        for edge in line['frames']:
            if a < edge < b:
                cuts.add(edge)
    cuts = sorted(cuts)
    for lo, hi in zip(cuts, cuts[1:]):
        for s in range(lo, hi, size):
            yield s, min(hi, s + size)


def encoder(out, threads):
    target = ['-f', 'null', '-'] if out is None else ['-movflags', '+faststart', str(out)]
    return subprocess.Popen([
        'ffmpeg', '-n', '-v', 'error', '-f', 'rawvideo', '-pixel_format', 'rgb24',
        '-video_size', f'{build.W}x{build.H}', '-framerate', str(build.FPS), '-i', 'pipe:0',
        '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-threads', str(threads),
        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv',
        *target], stdin=subprocess.PIPE)


def verify(kept):
    """Render the kept frames through the build's own functions and compare bytes."""
    if not kept:
        return 0
    saved = {}
    try:
        for key, name in [('sample', 'sample'), ('grade', 'grade_frame'), ('face', 'apply_face_separation')]:
            if key in ORIGINAL:
                saved[name] = getattr(build, name)
                setattr(build, name, ORIGINAL[key])
        for f, data in sorted(kept.items()):
            if build.compose(TL, f).tobytes() != data:
                raise SystemExit(f'verify: frame {f} differs from the per-frame compose()')
    finally:
        # Restore the exact checked paths (including any fallback), not a new round of FFmpeg probes.
        for name, path in saved.items():
            setattr(build, name, path)
    return len(kept)


_ENTRY_NAME = re.compile(r'[0-9a-f]{24}')
_CACHE_FILE = re.compile(r'(?:key|verified)\.json|[0-9]{6,}\.zst')


def _cache_entry(root_fd, name, evict=None):
    """Measure an owned entry, or remove it only if it still matches the scan."""
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
    try:
        files, size, newest = [], 0, 0
        with os.scandir(fd) as children:
            for child in children:
                info = child.stat(follow_symlinks=False)
                if not _CACHE_FILE.fullmatch(child.name) or not stat.S_ISREG(info.st_mode):
                    return None  # foreign content, link, or a write in progress
                size += info.st_size
                newest = max(newest, info.st_mtime_ns)
                files.append(child.name)
        if 'key.json' not in files:
            return None
        with os.fdopen(os.open('key.json', os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd), 'rb') as key:
            if hashlib.file_digest(key, 'sha256').hexdigest()[:24] != name:
                return None
        snapshot = (newest, size, os.fstat(fd).st_ino)
        if evict is not None:
            if snapshot != evict:
                return None
            for filename in files:
                os.unlink(filename, dir_fd=fd)
            os.rmdir(name, dir_fd=root_fd)
        return snapshot
    finally:
        os.close(fd)


def prune_cache(root, keep_bytes):
    """Evict only the renderer's own entries. Never follow links or empty an arbitrary directory."""
    try:
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        return
    try:
        entries = []
        for name in os.listdir(root_fd):
            if not _ENTRY_NAME.fullmatch(name):
                continue
            try:
                entry = _cache_entry(root_fd, name)
            except OSError:
                continue  # not a directory, inaccessible, or concurrently removed
            if entry:
                entries.append((entry, name))
        total = sum(entry[1] for entry, _ in entries)
        for entry, name in sorted(entries):
            if total <= keep_bytes:
                break
            try:
                if _cache_entry(root_fd, name, evict=entry):
                    total -= entry[1]
            except OSError:
                continue
    finally:
        os.close(root_fd)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('build_dir', type=Path)
    target = ap.add_mutually_exclusive_group(required=True)
    target.add_argument('--out', type=Path)
    target.add_argument('--hash', type=Path)
    target.add_argument('--null', action='store_true')
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--chunk', type=int, default=48)
    ap.add_argument('--encoder-threads', type=int, default=3,
                    help='x264 threads; 3 matches earlier exports bit for bit, more is faster with different bits')
    ap.add_argument('--frames')
    ap.add_argument('--verify', type=int, default=4, help='frames to recheck against the original path (0 to skip)')
    ap.add_argument('--cache', type=Path, default=Path.home() / 'Library/Caches/stream-render',
                    help='graded A-roll frame cache (safe to delete)')
    ap.add_argument('--no-cache', action='store_true')
    ap.add_argument('--cache-max-gb', type=float, default=8.0)
    args = ap.parse_args()
    global CACHE_ROOT
    CACHE_ROOT = None if args.no_cache else args.cache
    target = args.out or args.hash
    if target and (target.exists() or target.is_symlink()):
        raise SystemExit(f'{target} exists; never overwrite an export')
    if args.chunk < 1 or args.workers < 1 or args.verify < 0:
        ap.error('workers and chunk must be positive; verify must be nonnegative')
    load(args.build_dir.resolve())
    a, b = 0, TL['frames']
    if args.frames is not None:
        if not re.fullmatch(r'[0-9]+:[0-9]+', args.frames):
            ap.error('--frames must be A:B (end exclusive)')
        a, b = map(int, args.frames.split(':'))
    if not 0 <= a < b <= TL['frames']:
        ap.error('--frames must be a nonempty range inside the timeline')

    # Keep partial pictures and unverified hashes away from the requested path.
    with tempfile.TemporaryDirectory(dir=target.parent, prefix='.render-') if target else nullcontext() as d:
        staged = Path(d) / target.name if target else None
        elapsed, checked = render(args, a, b, staged)
        if target:
            os.link(staged, target)  # same filesystem; fails if another writer won the race
    print(f'done {b - a} frames in {elapsed:.1f} s = {(b - a) / elapsed:.2f} fps; '
          f'{checked} frames rechecked identical against the per-frame path', flush=True)


def render(args, a, b, staged):
    use_fast_paths()
    t0 = time.time()
    picks = set(random.Random(11).sample(range(a, b), min(args.verify, b - a)))

    sink = nullcontext() if args.hash else encoder(staged, args.encoder_threads)
    digests, kept, done = [], {}, a
    queued, checking = [], set()
    spans = chunks(a, b, args.chunk)
    with ThreadPoolExecutor(max_workers=1) as verifier:
        with sink as enc, get_context('fork').Pool(args.workers) as pool:
            def submit(span):
                return pool.apply_async(render_chunk, (span, picks if args.hash else None))

            pending = deque(map(submit, islice(spans, args.workers + 1)))
            while pending:
                start, frames, samples = pending.popleft().get()
                pending.extend(map(submit, islice(spans, 1)))
                assert start == done, (start, done)
                # Leave a full pool alone. Once a worker slot opens at the tail, check
                # ready samples in the parent while the remaining chunks drain.
                if kept and len(pending) < args.workers:
                    checking.update(kept)
                    queued.append(verifier.submit(verify, kept))
                    kept = {}
                if args.hash:
                    digests.extend(frames)
                    kept.update(samples)
                    done += len(frames)
                else:
                    for packed in frames:
                        data = _zstd().decompress(packed)
                        enc.stdin.write(data)
                        if done in picks:
                            kept[done] = data
                        done += 1
                print(f'frame {done} / {b} at {time.time() - t0:.1f} s', flush=True)
            # Pool.__exit__ terminates live workers. Let successful workers exit normally
            # instead of interrupting their finalizers with the cancellation handler.
            pool.close()
            pool.join()
        if enc is not None and enc.returncode != 0:
            raise SystemExit('encoder failed')
        if done != b or checking | kept.keys() != picks:
            raise SystemExit('incomplete frame range or verification samples')
        elapsed = time.time() - t0
        checked = sum(batch.result() for batch in queued) + verify(kept)
    if args.hash:
        staged.write_text(''.join(digests))
    if CACHE_ROOT:
        prune_cache(CACHE_ROOT, int(args.cache_max_gb * 1e9))
    return elapsed, checked


def cancel(signum, frame):
    raise SystemExit(128 + signum)  # let the staging and encoder contexts unwind


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, cancel)
    main()
