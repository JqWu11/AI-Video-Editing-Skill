#!/usr/bin/env python3
"""Conform a compositor build's sound mix from its timeline.json in one FFmpeg run.

Usage: mix_timeline_audio.py BUILD_DIR OUT.wav --takes DIR --sounds DIR [--frames A:B] [--no-shutters] [--trim-db -0.2]

Use the picture's same end-exclusive frame range for a preview. The mix keeps the original
bed, timing, limiter history and look-ahead, then trims to exact samples. This is not a seek.

Voice: each timeline line's source_in..source_out from its take, atempo, trimmed or padded to its
frame span, concatenated, then +audio.voice_gain_db.
Music: audio.music bed, its section looped once with a crossfade, faded in and out at the timeline ends.
Cues: every audio.cues entry, normalised to its peak_db, delayed to its frame; reel-shutters start at source_in.
Then the timeline's limiter and a uniform export trim, as 32-bit float WAV at 48 kHz.

It measures each distinct cue sound once, all at the same time, before the mix, and refuses to
overwrite OUT.
"""
import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SR = 48000


def peak_db(path, start, dur):
    """The loudest sample of path from start for dur seconds, in dBFS, as FFmpeg's volumedetect reads it."""
    args = ['ffmpeg', '-hide_banner', '-nostats']
    if start:
        args += ['-ss', f'{start}']
    args += ['-i', str(path)]
    if dur:
        args += ['-t', f'{dur}']
    err = subprocess.run(args + ['-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
    found = re.search(r'max_volume: (-?[\d.]+) dB', err)
    if not found:
        raise SystemExit(f'could not measure the peak of {path} (silent, missing or unreadable)')
    return float(found.group(1))


def cue_peaks(cues, sounds, jobs=8):
    """Measure every distinct (file, start, trim) once, in parallel."""
    keys = sorted({(c['file'], c.get('source_in', 0), c.get('trim')) for c in cues}, key=repr)
    with ThreadPoolExecutor(max(1, min(jobs, len(keys)))) as pool:
        values = list(pool.map(lambda k: peak_db(sounds / k[0], k[1], k[2]), keys))
    return dict(zip(keys, values))


def mix_command(tl, takes, sounds, out, no_shutters=False, trim_db=-0.2, peaks=None, frames=None):
    """The FFmpeg argv for the whole mix, and the cue log rows (id, frame, sample, gain dB)."""
    fps = tl['fps']
    if fps <= 0 or SR % fps:
        raise SystemExit(f'{fps} fps does not divide {SR} Hz into whole samples per frame')
    spf = int(SR // fps)
    audio = tl['audio']
    end_s = tl['frames'] / fps
    end_n = tl['frames'] * spf
    first, stop = 0, end_n
    if frames is not None:
        if not re.fullmatch(r'[0-9]+:[0-9]+', frames):
            raise SystemExit('--frames must be A:B (end exclusive)')
        first, stop = (int(f) * spf for f in frames.split(':'))
        if not 0 <= first < stop <= end_n:
            raise SystemExit('--frames must be a nonempty range inside the timeline')
    # Preserve all preceding audio and even the longest supported alimiter look-ahead (80 ms).
    through = stop + SR * 80 // 1000 if stop < end_n else None
    inputs, fc, voice = [], [], []
    voice_samples = 0
    for line in tl['lines']:
        if through is not None and voice_samples >= through:
            break
        i = len(inputs) // 2
        inputs += ['-i', str(takes / line['source'])]
        n = (line['frames'][1] - line['frames'][0]) * spf
        voice_samples += n
        fc.append(f"[{i}:a:0]aformat=sample_fmts=fltp:sample_rates={SR}:channel_layouts=stereo,"
                  f"atrim=start={line['source_in']}:end={line['source_out']},asetpts=PTS-STARTPTS,"
                  f"atempo={line['atempo']},apad=whole_len={n},atrim=end_sample={n},asetpts=PTS-STARTPTS[v{i}]")
        voice.append(f'[v{i}]')
    fc.append(''.join(voice) + f"concat=n={len(voice)}:v=0:a=1,volume={audio['voice_gain_db']}dB[voice]")

    m = audio['music']
    i = len(inputs) // 2
    inputs += ['-i', str(sounds / m['file'])]
    s0, s1 = m['section_s']
    x = m['loop_crossfade_s']
    fc += [f"[{i}:a]aformat=sample_fmts=fltp:sample_rates={SR}:channel_layouts=stereo,volume={m['gain_db']}dB,asplit=2[ma][mb]",
           f"[ma]atrim={s0}:{s1},asetpts=PTS-STARTPTS[r1]", f"[mb]atrim={s0}:{s1},asetpts=PTS-STARTPTS[r2]",
           f"[r1][r2]acrossfade=d={m['section_crossfade_s']}:c1=qsin:c2=qsin,asplit=3[m1][m2][m3]",
           f"[m1]atrim=0:{x},asetpts=PTS-STARTPTS,afade=t=in:d={x}:curve=qsin[h1]",
           f"[m2]atrim={end_s}:{end_s + x},asetpts=PTS-STARTPTS,afade=t=out:d={x}:curve=qsin[h2]",
           f"[m3]atrim={x}:{end_s},asetpts=PTS-STARTPTS[rest]",
           "[h1][h2]amix=inputs=2:normalize=0:duration=longest[head]",
           "[head][rest]concat=n=2:v=0:a=1[bed]"]
    names = ['[voice]', '[bed]']
    cues = [c for c in audio['cues'] if not (no_shutters and c.get('track') == 'reel-shutters')
            and (through is None or c['frame'] * spf < through)]
    if peaks is None:
        peaks = cue_peaks(cues, sounds)
    log = []
    for c in cues:
        i = len(inputs) // 2
        start = c.get('source_in', 0)
        trim = c.get('trim')
        inputs += ['-i', str(sounds / c['file'])]
        g = c['peak_db'] - peaks[(c['file'], start, trim)]
        lab = f'c{i}'
        ch = f"[{i}:a]aformat=sample_fmts=fltp:sample_rates={SR}:channel_layouts=stereo,"
        if start or trim:
            ch += f"atrim=start={start}" + (f":duration={trim}" if trim else '') + ",asetpts=PTS-STARTPTS,"
        ch += f"volume={g:.4f}dB,"
        if 'fade_out' in c:
            ch += f"afade=t=out:st={trim - c['fade_out']:.6f}:d={c['fade_out']:.6f},"
        ch += f"adelay=delays={c['frame'] * spf}S:all=1[{lab}]"
        fc.append(ch)
        names.append(f'[{lab}]')
        log.append((c['id'], c['frame'], c['frame'] * spf, round(g, 2)))
    crop = f'atrim=end_sample={stop}'
    if first:
        crop += f':start_sample={first},asetpts=PTS-STARTPTS'
    fc.append(''.join(names) + f"amix=inputs={len(names)}:normalize=0:duration=first,"
              f"alimiter=limit={audio['limiter_linear']}:level=disabled:latency=1,volume={trim_db}dB,"
              f"apad=whole_len={stop},{crop}[o]")
    argv = ['ffmpeg', '-n', '-nostdin', '-hide_banner', '-loglevel', 'error', *inputs,
            '-filter_complex', ';'.join(fc), '-map', '[o]', '-c:a', 'pcm_f32le', '-ar', str(SR), str(out)]
    return argv, log, stop - first


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('build_dir', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--takes', type=Path, required=True, help='folder holding the timeline lines\' source takes')
    ap.add_argument('--sounds', type=Path, required=True, help='folder holding the music bed and cue files')
    ap.add_argument('--frames', metavar='A:B', help='match the picture preview range, end exclusive')
    ap.add_argument('--no-shutters', action='store_true', help='leave out the reel-shutters track')
    ap.add_argument('--trim-db', type=float, default=-0.2, help='uniform gain after the limiter (default -0.2)')
    a = ap.parse_args(argv)
    if a.out.exists():
        raise SystemExit(f'{a.out} exists; pick an unused path')
    tl = json.loads((a.build_dir / 'timeline.json').read_text())
    cmd, log, end_n = mix_command(tl, a.takes, a.sounds, a.out, a.no_shutters, a.trim_db, frames=a.frames)
    subprocess.run(cmd, check=True)
    for row in log:
        print('cue', *row)
    print('wrote', a.out, end_n, 'samples')


if __name__ == '__main__':
    sys.exit(main())
