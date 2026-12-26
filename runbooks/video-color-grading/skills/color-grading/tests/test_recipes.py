#!/usr/bin/env python3
"""Run the bash recipes printed in ../SKILL.md on a synthetic clip and check what they promise.

Run: python3 -B test_recipes.py   (needs only the system FFmpeg, ffprobe and bash)
"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / 'SKILL.md'

HIGHLIGHT = ("split=3[hb][hd][hm];[hd]colorchannelmixer=rr=HK:gg=HK:bb=HK[hdk];[hm]colorchannelmixer="
             "rr=.2126:rg=.7152:rb=.0722:gr=.2126:gg=.7152:gb=.0722:br=.2126:bg=.7152:bb=.0722,"
             "curves=all='0/0 0.55/0 0.9/1 1/1',gblur=sigma=30[hmk];[hb][hdk][hmk]maskedmerge")

GRADES = {
    'natural': ["format=gbrpf32le,exposure=exposure=0.12,format=gbrp16le,", "colortemperature=temperature=6500:pl=1,",
                HIGHLIGHT.replace('HK', '0.78') + ",",
                "curves=master='0/0.015 0.25/0.26 0.5/0.53 0.75/0.77 0.9/0.88 1/0.94',",
                "vibrance=intensity=0.08,", "format=yuv444p,eq=saturation=1.04"],
    'cinematic': ["format=gbrpf32le,exposure=exposure=0.05,format=gbrp16le,", HIGHLIGHT.replace('HK', '0.72') + ",",
                  "colorbalance=rs=-0.04:gs=0.0:bs=0.05:rh=0.03:gh=0.01:bh=-0.03:pl=1,",
                  "format=yuv444p,eq=saturation=0.92"],
    'contrast': ["format=gbrpf32le,exposure=exposure=0.18,format=gbrp16le,", HIGHLIGHT.replace('HK', '0.75') + ",",
                 "curves=master='0/0.01 0.15/0.11 0.35/0.33 0.55/0.6 0.78/0.84 0.92/0.91 1/0.95',",
                 "format=yuv444p,eq=saturation=0.98"],
}

# The one-grade-per-run still from before stills.sh, as a reference.
ONE_STILL = r'''
chain=$(tr -d '\n' < "$3")
ffmpeg -nostdin -v error -y ${IN_OPTS} -ss "$2" -i "$1" -filter_complex "[0:v]${TOSDR},${chain},scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,scale=in_color_matrix=bt709:in_range=tv,format=rgb24" -frames:v 1 -update 1 "$4"
'''


def recipe(name):
    """The fenced bash block in SKILL.md whose comment line starts with `# name`."""
    for block in re.findall(r'```bash\n(.*?)```', SKILL.read_text(), re.S):
        if re.search(rf'^# {re.escape(name)}\b', block, re.M):
            return block
    raise AssertionError(f'{name} not found in SKILL.md')


def pixels(png):
    return subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(png), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'])


class Recipes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.clip = cls.d / 'clip.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=30:d=6',
                        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(cls.clip)], check=True)
        for name, lines in GRADES.items():
            (cls.d / f'{name}.txt').write_text('\n'.join(lines) + '\n')
        cls.env = {'IN_OPTS': '', 'TOSDR': 'null', 'PATH': '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin'}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def bash(self, script, *args):
        path = self.d / 'run.sh'
        path.write_text(script)
        subprocess.run(['bash', str(path), *map(str, args)], check=True, env=self.env)

    def test_stills_match_one_run_per_grade(self):
        out = self.d / 'stills'
        out.mkdir()
        files = [self.d / f'{g}.txt' for g in GRADES]
        self.bash(recipe('stills.sh'), self.clip, 2.5, out, *files)
        for g in GRADES:
            ref = self.d / f'ref-{g}.png'
            self.bash(ONE_STILL, self.clip, 2.5, self.d / f'{g}.txt', ref)
            self.assertTrue(pixels(ref), g)
            self.assertEqual(pixels(out / f'{g}.png'), pixels(ref), g)

    def test_one_grade_also_works(self):
        out = self.d / 'single'
        out.mkdir()
        self.bash(recipe('stills.sh'), self.clip, 1.0, out, self.d / 'natural.txt')
        self.assertTrue((out / 'natural.png').stat().st_size > 0)

    def test_scan_samples_before_the_conversion_with_the_same_readings(self):
        scan = recipe('scan.sh')
        self.assertIn('fps=2,${TOSDR}', scan)
        old = scan.replace('fps=2,${TOSDR}', '${TOSDR},fps=2')
        # Use a real conversion so the order matters: scale to limited range and back.
        self.env['TOSDR'] = 'scale=out_range=pc,format=yuv420p'
        try:
            self.bash(scan, self.clip, self.d / 'new.tsv')
            self.bash(old, self.clip, self.d / 'old.tsv')
        finally:
            self.env['TOSDR'] = 'null'
        new = (self.d / 'new.tsv').read_text()
        self.assertEqual(len(new.splitlines()), 12)
        self.assertEqual(new, (self.d / 'old.tsv').read_text())


if __name__ == '__main__':
    unittest.main()
