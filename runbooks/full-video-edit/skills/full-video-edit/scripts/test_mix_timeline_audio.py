#!/usr/bin/env python3
"""Tests for mix_timeline_audio.py on a synthetic build (system FFmpeg only).

Run: python3 -B test_mix_timeline_audio.py
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mix_timeline_audio as M  # noqa: E402


def make(path, src):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', src, *(['-c:a', 'aac'] if path.suffix in ('.mov', '.mp4') else []),
                    str(path)], check=True)


def samples(wav):
    return subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(wav), '-f', 'f32le', '-'])


class Mix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = cls.d = Path(cls.tmp.name)
        (d / 'takes').mkdir()
        (d / 'sounds').mkdir()
        (d / 'build').mkdir()
        make(d / 'takes/a.mov', 'sine=f=220:d=4:r=48000')
        make(d / 'takes/b.mov', 'sine=f=330:d=4:r=48000')
        make(d / 'sounds/bed.mp4', 'sine=f=110:d=12:r=48000')
        make(d / 'sounds/hit.wav', 'sine=f=880:d=1:r=44100,volume=0.3')
        make(d / 'sounds/click.wav', 'sine=f=1200:d=0.5:r=48000,volume=0.6')
        cls.tl = {
            'fps': 30, 'frames': 120,
            'lines': [{'source': 'a.mov', 'source_in': 0.5, 'source_out': 2.5, 'atempo': 1.0, 'frames': [0, 60]},
                      {'source': 'b.mov', 'source_in': 1.0, 'source_out': 2.8, 'atempo': 1.1, 'frames': [60, 120]}],
            'audio': {'voice_gain_db': 1.5, 'limiter_linear': 0.9,
                      'music': {'file': 'bed.mp4', 'gain_db': -14.5, 'section_s': [1.0, 6.0],
                                'section_crossfade_s': 1.2, 'loop_crossfade_s': 1.5},
                      'cues': [{'id': 'hit1', 'file': 'hit.wav', 'frame': 10, 'peak_db': -14, 'trim': 0.8, 'fade_out': 0.2},
                               {'id': 'hit2', 'file': 'hit.wav', 'frame': 70, 'peak_db': -12, 'trim': 0.8},
                               {'id': 'click1', 'file': 'click.wav', 'frame': 40, 'peak_db': -10},
                               {'id': 'shut', 'file': 'click.wav', 'frame': 90, 'peak_db': -10, 'source_in': 0.1,
                                'trim': 0.3, 'track': 'reel-shutters'}]}}
        (d / 'build/timeline.json').write_text(json.dumps(cls.tl))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_mix(self, name, *extra):
        out = self.d / name
        M.main([str(self.d / 'build'), str(out), '--takes', str(self.d / 'takes'), '--sounds', str(self.d / 'sounds'), *extra])
        return out

    def test_whole_length_at_48k_float(self):
        out = self.run_mix('whole.wav')
        info = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_name,sample_rate,channels',
                                        '-of', 'csv=p=0', str(out)], text=True).strip()
        self.assertEqual(info, 'pcm_f32le,48000,2')
        self.assertEqual(len(samples(out)), 120 * 1600 * 2 * 4)

    def test_preview_ranges_are_exact_slices_of_the_full_mix(self):
        raw = samples(self.run_mix('reference.wav'))
        stride = 1600 * 2 * 4  # 48 kHz at 30 fps, stereo float32
        for a, b in [(0, 30), (0, 90), (39, 76), (59, 60), (90, 120)]:
            with self.subTest(start=a, stop=b):
                got = samples(self.run_mix(f'preview-{a}-{b}.wav', '--frames', f'{a}:{b}'))
                self.assertEqual(got, raw[a * stride:b * stride])

    def test_preview_skips_future_inputs_but_keeps_limiter_context(self):
        def plan(stop):
            keys = {(c['file'], c.get('source_in', 0), c.get('trim')): -10 for c in self.tl['audio']['cues']}
            return M.mix_command(self.tl, self.d / 'takes', self.d / 'sounds', self.d / 'out.wav',
                                 peaks=keys, frames=f'0:{stop}')
        args, log, n = plan(30)
        self.assertNotIn(str(self.d / 'takes/b.mov'), args)
        self.assertNotIn(str(self.d / 'sounds/click.wav'), args)
        self.assertEqual([row[0] for row in log], ['hit1'])
        self.assertEqual(n, 48000)
        self.assertIn(str(self.d / 'takes/b.mov'), plan(60)[0])
        _, hook_log, hook_n = plan(90)
        self.assertIn('shut', [row[0] for row in hook_log])
        self.assertEqual(hook_n, 144000)  # a cue's source_in is not the preview start

    def test_bad_preview_ranges_fail_before_measuring_sounds(self):
        with mock.patch.object(M, 'cue_peaks') as measure:
            for span in ['', '3', '-1:30', '1.5:3', '3:3', '5:2', '0:121', '0:30:60']:
                with self.subTest(span=span), self.assertRaises(SystemExit):
                    M.mix_command(self.tl, self.d, self.d, self.d / 'out.wav', frames=span)
            measure.assert_not_called()

    def test_parallel_peaks_equal_one_by_one_and_each_sound_measured_once(self):
        cues = self.tl['audio']['cues']
        calls = []
        real = M.peak_db
        with mock.patch.object(M, 'peak_db', side_effect=lambda *a: calls.append(a) or real(*a)):
            peaks = M.cue_peaks(cues, self.d / 'sounds')
        self.assertEqual(len(calls), 3)  # hit.wav twice with the same trim counts once
        for c in cues:
            key = (c['file'], c.get('source_in', 0), c.get('trim'))
            self.assertEqual(peaks[key], real(self.d / 'sounds' / c['file'], key[1], key[2]))

    def test_same_mix_as_measuring_inside_the_loop(self):
        new = self.run_mix('new.wav')
        ref = self.d / 'ref.wav'
        sounds = self.d / 'sounds'
        one_by_one = {(c['file'], c.get('source_in', 0), c.get('trim')): M.peak_db(sounds / c['file'], c.get('source_in', 0), c.get('trim'))
                      for c in self.tl['audio']['cues']}
        cmd, _, _ = M.mix_command(self.tl, self.d / 'takes', sounds, ref, peaks=one_by_one)
        subprocess.run(cmd, check=True)
        self.assertEqual(new.read_bytes(), ref.read_bytes())

    def test_no_shutters_drops_only_the_shutter_track(self):
        cmd, log, _ = M.mix_command(self.tl, self.d / 'takes', self.d / 'sounds', self.d / 'x.wav', no_shutters=True)
        self.assertEqual([row[0] for row in log], ['hit1', 'hit2', 'click1'])
        self.assertIn('amix=inputs=5:', cmd[cmd.index('-filter_complex') + 1])

    def test_refuses_to_overwrite(self):
        out = self.d / 'taken.wav'
        out.write_bytes(b'keep')
        with self.assertRaises(SystemExit):
            self.run_mix('taken.wav')
        self.assertEqual(out.read_bytes(), b'keep')

    def test_frame_rate_must_divide_48k(self):
        for fps in (0, -30, 23.976):
            with self.subTest(fps=fps), self.assertRaises(SystemExit):
                M.mix_command(dict(self.tl, fps=fps), self.d / 'takes', self.d / 'sounds', self.d / 'y.wav', peaks={})

    def test_unreadable_cue_names_the_file(self):
        with self.assertRaises(SystemExit) as e:
            M.peak_db(self.d / 'sounds/missing.wav', 0, None)
        self.assertIn('missing.wav', str(e.exception))


if __name__ == '__main__':
    unittest.main()
