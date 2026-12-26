---
name: color-grading
description: Color-grade video footage with the system FFmpeg. Analyze representative frames and waveforms, build three preview grades (natural and clean, cinematic with deeper shadows, high-contrast professional talking head), compare before and after frames, and apply the chosen grade to the working timeline only after the captain approves it. Use on every A-roll in a video edit, and whenever footage needs exposure, white balance, highlight, shadow, skin tone, LUT or shot-matching work.
---

# Color grading with FFmpeg

Grade with the FFmpeg and ffprobe already on the computer. The controls are exposure, brightness, contrast, highlights, shadows, saturation, white balance, gamma, tone curves and cinematic LUTs. Measure every take before you grade it. Show the captain three preview grades as before and after stills. Apply a grade to the working timeline only after the captain picks one.

## Rules that always hold

- **Originals stay untouched.** Read source footage only. Never write into, re-encode over, move, rename or delete it. Put analysis, previews and graded clips in a `grade/` folder inside the edit project, or in your task's scratch folder for tests, never in the footage folder. Give every output a new name and never overwrite an earlier export.
- **The captain approves before the timeline changes.** Preview stills are not approval. Neither is silence, an approved edit brief, or praise for something else. Apply only the grade the captain picked, with only the changes they asked for. Any other change goes back to them as new previews.
- **A-roll.** Use one exact approved color chain for every A-roll take, including inset and full-screen shots. Exposure, brightness, white balance, tint, highlight and shadow controls, curves, saturation, LUT and any approved background treatment within the shot all share the same settings. Do not add per-take filters, overrides or automatic matching. The grade changes only color and tone: no crop, pad, zoom, rotate, flip, stabilize or sized scale. `scale` appears only for color conversion. Existing framing, dimensions, frame count and timing stay unchanged.
- **Render only what the step needs.** Previews are stills. Rebuild video intermediates only if the timeline needs them; otherwise update the live grade and verify stills. A new finished video waits until the captain asks for one.
- **No new dependencies.** Use the system FFmpeg. Ask before installing anything or downloading a LUT from the web. A LUT the captain supplies is fine.
- **Reserve heavy runs.** One still or one waveform is light. A whole-take scan or a clip render goes through `infinitary-load-axi run`. A 4 s 1080p HLG clip graded and encoded with x264 peaked at about 950 MiB.
- **Run recipes from bash scripts.** zsh reads `$HL[g]` as an array subscript and breaks filter graphs. Write `${HL}` and run each recipe with `bash`.

Check the FFmpeg build with `ffmpeg -hide_banner -filters`. The Homebrew FFmpeg 9.1 build this was written against (Apple Silicon macOS) has `eq`, `exposure`, `curves`, `colorbalance`, `colortemperature`, `colorchannelmixer`, `vibrance`, `lut3d`, `haldclut`, `haldclutsrc`, `signalstats`, `waveform`, `vectorscope`, `maskedmerge`, `gblur` and `scale_vt`. It lacks `zscale`, `libplacebo` and `drawtext`, so it cannot tone-map HDR in software or write labels onto frames.

## 1. Probe every clip

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,pix_fmt,r_frame_rate,color_range,color_space,color_transfer,color_primaries:stream_side_data=side_data_type -of compact "$CLIP"
```

Record each clip's role (A-roll or B-roll), take and shot. Classify its transfer:

- `bt709` or empty: SDR.
- `arib-std-b67`: HLG HDR. iPhone footage is usually HLG, often with a Dolby Vision side-data record.
- `smpte2084`: PQ HDR.

Note `color_range`: `tv` is limited range (8-bit black 16, white 235) and `pc` is full range.

## 2. Bring HDR to SDR without losing the sun

The HDR to SDR conversion decides whether strong sunlight survives. HLG keeps highlight detail above SDR white. A conversion that maps it straight into SDR, such as a plain HLG-to-SDR `.cube` LUT, clips everything above that white. Sunlit skin and bright windows then turn flat white, and no later grade brings them back. Use the VideoToolbox tone map instead, which rolls highlights off:

```bash
export IN_OPTS="-hwaccel videotoolbox -hwaccel_output_format videotoolbox_vld"
export TOSDR="scale_vt=color_matrix=bt709:color_primaries=bt709:color_transfer=bt709,hwdownload,format=p010le"
```

`hwdownload` needs `format=p010le`; `nv12` fails. This was tested on HLG only. For PQ, check the first still against the waveform before trusting it. On stand-in copies of real talking-head takes, the timeline's HLG LUT clipped 8.7 to 11.2 percent of each frame, and the sunlit cheek's 90th percentile sat at Y 235. The tone map clipped 0.00 to 0.02 percent.

If the timeline already converts HDR, measure its output in step 3. If that conversion clips highlights the source still holds, the approved grade replaces the conversion. The before frame then shows the current conversion, so the captain sees what changes. For SDR clips, start from the decoded picture with `export IN_OPTS="" TOSDR="null"`. The scripts below read both variables. Highlights already clipped in an SDR source can only be rolled off, not recovered. Say so on the card.

## 3. Analyze before grading

Pick representative frames for every take. Scan the take at 2 fps through `${TOSDR}`, then take three frames: the median frame, the frame with the brightest highlights and the frame with the darkest shadows. Add any frame where the subject is visibly sun-hit. The scan drops to 2 fps before the tone map, so only the sampled frames are converted and downloaded; the readings are the same as converting every frame.

```bash
#!/bin/bash
# scan.sh CLIP OUT.tsv: time, YLOW, YAVG, YHIGH every half second. Reads IN_OPTS and TOSDR from step 2.
ffmpeg -nostdin -v error ${IN_OPTS} -i "$1" \
  -vf "fps=2,${TOSDR},scale=out_color_matrix=bt709:out_range=tv,format=yuv444p,signalstats,metadata=print:file=-" -f null - \
| awk '/^frame:/{for(i=1;i<=NF;i++) if($i ~ /^pts_time:/){split($i,p,":"); t=p[2]}}
       /signalstats.YLOW=/{split($0,v,"="); lo[t]=v[2]} /signalstats.YAVG=/{split($0,v,"="); av[t]=v[2]}
       /signalstats.YHIGH=/{split($0,v,"="); hi[t]=v[2]; print t"\t"lo[t]"\t"av[t]"\t"hi[t]}' > "$2"
echo "median: $(sort -t$'\t' -k3,3n "$2" | awk '{a[NR]=$1} END{print a[int((NR+1)/2)]}') s"
echo "brightest: $(sort -t$'\t' -k4,4nr "$2" | head -1 | cut -f1) s"
echo "darkest: $(sort -t$'\t' -k2,2n "$2" | head -1 | cut -f1) s"
```

Export each picked frame as a PNG, using the same conversion, then measure it. One FFmpeg run decodes the image once for the frame, the clipped and crushed shares and every patch; three graded stills with three patches each take about 0.65 s, against 2 s with a run per reading.

```bash
#!/bin/bash
# measure.sh IMAGE [w:h:x:y ...]: 8-bit BT.709 limited-range readings for the frame and each skin or neutral patch.
in="$1"; shift
norm="scale=out_color_matrix=bt709:out_range=tv,format=yuv444p"
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
# One decode: split into the frame, the clipped and crushed masks, and one branch per patch.
n=$((3 + $#)); g="[0:v]${norm},split=${n}"; for ((k = 0; k < n; k++)); do g+="[s$k]"; done
g+=";[s1]lutyuv=y='if(gte(val,235),235,16)':u=128:v=128,signalstats,metadata=print:file=$t/clip,nullsink"
g+=";[s2]lutyuv=y='if(lte(val,17),235,16)':u=128:v=128,signalstats,metadata=print:file=$t/crush,nullsink"
k=3; for c in "$@"; do g+=";[s$k]crop=${c},signalstats,metadata=print:file=$t/p$k,nullsink"; k=$((k + 1)); done
g+=";[s0]signalstats,metadata=print:file=$t/frame"
ffmpeg -nostdin -v error -i "$in" -filter_complex "$g" -f null - || exit 1
share() { grep -o 'signalstats.YAVG=[0-9.]*' "$1" | sed 's/.*=//' | awk '{printf "%.2f", ($1-16)/219*100}'; }
tr ' ' '\n' < "$t/frame" \
  | grep -E 'signalstats.(YMIN|YLOW|YAVG|YHIGH|YMAX|SATAVG)=' | sed 's/lavfi.signalstats.//' \
  | awk -F= '{s[$1]+=$2;n[$1]++} END{printf "frame: YMIN %.0f YLOW %.0f YAVG %.0f YHIGH %.0f YMAX %.0f SATAVG %.1f", s["YMIN"]/n["YMIN"], s["YLOW"]/n["YLOW"], s["YAVG"]/n["YAVG"], s["YHIGH"]/n["YHIGH"], s["YMAX"]/n["YMAX"], s["SATAVG"]/n["SATAVG"]}'
echo " clipped% $(share "$t/clip") crushed% $(share "$t/crush")"
k=3; for c in "$@"; do
  tr ' ' '\n' < "$t/p$k" \
  | grep -E 'signalstats.(YAVG|YHIGH|YMAX|UAVG|VAVG)=' | sed 's/lavfi.signalstats.//' \
  | awk -F= -v c="$c" '{s[$1]+=$2;n[$1]++} END{u=s["UAVG"]/n["UAVG"]-128; v=s["VAVG"]/n["VAVG"]-128; h=atan2(v,u)*180/3.14159265; if(h<0)h+=360; printf "patch %s: Y %.0f YHIGH %.0f YMAX %.0f hue %.1f chroma %.1f\n", c, s["YAVG"]/n["YAVG"], s["YHIGH"]/n["YHIGH"], s["YMAX"]/n["YMAX"], h, sqrt(u*u+v*v)}'
  k=$((k + 1))
done
```

How to read it:

- `YLOW` and `YHIGH` are the 10th and 90th percentiles of luma. IRE = (Y − 16) / 219 × 100.
- `clipped%` is the share of the frame at Y 235 or above. `crushed%` is the share at Y 17 or below.
- Hue is the vectorscope angle, `atan2(V−128, U−128)`. The skin tone line sits near 123°. Lower angles lean red or magenta, higher ones yellow. Chroma is the distance from neutral.
- Measure skin with two 40 to 80 px patches per take on the median frame: the sunlit cheek and the shaded cheek. Keep them clear of hair, eyes, beard and shine. Keep the coordinates for that take. A patch is a measurement crop only and never touches the picture.
- Measure white balance on something neutral lit by the subject's light, such as a white wall or a gray shirt. A chroma under about 6 is neutral. Sunlit concrete reads warm even when the balance is right.

Make a waveform for the brightest frame of each take:

```bash
ffmpeg -nostdin -v error -i FRAME.png -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv444p,waveform=mode=column:components=1:display=overlay:graticule=green:flags=numbers+dots:scale=ire:intensity=0.08" -update 1 FRAME-waveform.png
```

A flat line at 100 IRE across a window or a face is clipping. Add a vectorscope (`vectorscope=mode=color4:graticule=green`) when skin looks off.

Write `grade/analysis.md` before grading. For each take, give its format and conversion, levels, clipped and crushed shares, skin and neutral readings, and the problems you saw: sun on skin, blown windows, a dark face, a color cast, or a take that does not match the others.

## 4. Targets

These are starting points. Your eyes on the still decide, and the numbers catch what eyes miss.

- **Highlights:** no clipped skin, with the sunlit cheek's YHIGH at or below 215 (about 91 IRE). Whole-frame `clipped%` at or below 0.5, left only for specular glints and the sun itself. Windows keep visible detail, with no flat line at 100 IRE on the waveform.
- **Shadows:** `crushed%` at or below 0.5. Dark clothing still shows texture at 100 percent zoom. Black never drops below Y 16. Deeper shadows lower the toe of the curve, not the black floor.
- **Skin:** sunlit cheek at 60 to 75 IRE (Y 147 to 180) and shaded cheek at 50 to 68 IRE. Use 115° to 135° as a starting hue check, and compare chroma against the same frame before grading to catch oversaturation.
- **Consistency:** verify equality of the settings, not of the pixel readings. Report visible or measured lighting differences in the recordings; do not match brightness or color by take. If one take warrants a change, test the same change on the entire set and report any remaining outliers.

## 5. Build a grade: order and controls

Each preview option has one shared recipe for both **balance** (exposure, white balance and highlight pull) and **look** (tone curve, split tone, LUT and saturation). Tune one set of values against representative bright and dark takes, then verify that exact chain on every take. Keep each part in a text file, one filter per line, and join the lines with `tr -d '\n'` when you run it. The chain goes after `${TOSDR}`, in this order:

1. **Exposure:** `format=gbrpf32le,exposure=exposure=EV,format=gbrp16le`. `exposure` works only on float RGB. Use steps of 0.05 to 0.3.
2. **White balance:** `colortemperature=temperature=K:pl=1`. Lower K warms and higher K cools, and 6500 is close to no change. Correct tint with `colorbalance=gm=±0.03:pl=1` (positive is greener).
3. **Highlight recovery for strong sun on skin and background:** a soft luma mask blends in a darker copy only where the picture is bright. It pulls down a sunlit cheek and a bright window together but leaves midtones alone. `HK` is the gain in the bright areas, 0.65 to 0.85 (lower pulls harder). The mask ramps from luma 0.55 to 0.9. `sigma` is 20 to 40 at 1080p, so the pull follows whole regions, not edges.

   ```
   split=3[hb][hd][hm];[hd]colorchannelmixer=rr=HK:gg=HK:bb=HK[hdk];[hm]colorchannelmixer=rr=.2126:rg=.7152:rb=.0722:gr=.2126:gg=.7152:gb=.0722:br=.2126:bg=.7152:bb=.0722,curves=all='0/0 0.55/0 0.9/1 1/1',gblur=sigma=30[hmk];[hb][hdk][hmk]maskedmerge
   ```

   It is spatial, so it can never go inside a LUT.
4. **Shadows:** set the low points of the tone curve. For example, `0/0.015 0.25/0.26` lifts shadows and `0/0.025 0.12/0.07` deepens them over a safe black floor. For a local lift, build the highlight recovery graph with two changes. Make the mask `curves=all='0/1 0.2/1 0.45/0 1/0'`, and make the second copy `curves=all='0/0 0.25/0.32 1/1'` instead of a gain. A gain there would also brighten highlights near dark areas.
5. **Tone curve and contrast:** `curves=master='x/y ...'`, or per channel with `red=`, `green=` and `blue=`. An S-curve adds contrast. A top point below 1, such as `1/0.94`, keeps white off the clip. `colorbalance=rs=..:bs=..:rh=..:bh=..:pl=1` splits shadow and highlight color without moving lightness.
6. **Cinematic LUT (optional):** `lut3d=file='LOOK.cube':interp=tetrahedral` reads `.cube`, `.3dl`, `.dat`, `.m3d` and `.csp`. For a Hald image, use `[g]format=rgb48le[m];[m][1:v]haldclut`. Convert the main input to packed RGB first, because planar `gbrp16le` input gives scrambled colors in this build. To make your own LUT without downloading one, bake the look's per-pixel filters into a Hald image:

   ```bash
   ffmpeg -f lavfi -i haldclutsrc=level=8 -vf "curves=...,colorbalance=...,format=rgb24" -frames:v 1 -update 1 grade/LOOK-hald8.png
   ```

   On the stand-ins, the baked look matched the direct filters at 47 dB PSNR. For LUT strength, split the stream, apply the LUT to one branch, and mix it back with `blend=all_mode=normal:all_opacity=0.6`.
7. **Saturation:** `vibrance=intensity=` boosts muted colors more than skin. Final trims go last as `format=yuv444p,eq=saturation=..:gamma=..:brightness=..:contrast=..`. `eq` works only in 8-bit YUV, so it must come last. It also carries brightness, gamma (with `gamma_r`, `gamma_g` and `gamma_b`) and quick contrast.
8. **Output:** `scale=out_color_matrix=bt709:out_range=tv,format=yuv420p`. Tag the encode `-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv`.

## 6. The three preview grades

These are starting recipes, tested on HLG iPhone talking-head takes in strong window sun after `${TOSDR}`. For each option, tune EV, K and HK for the set as a whole and use the resulting chain unchanged on every take.

**Natural and clean** keeps the face true to life, holds the sun and leaves shadows open.

```
format=gbrpf32le,exposure=exposure=0.12,format=gbrp16le,
colortemperature=temperature=6500:pl=1,
<highlight recovery with HK=0.78>,
curves=master='0/0.015 0.25/0.26 0.5/0.53 0.75/0.77 0.9/0.88 1/0.94',
vibrance=intensity=0.08,
format=yuv444p,eq=saturation=1.04
```

**Cinematic with deeper shadows** has a darker toe, cool shadows, warm highlights and less saturation.

```
format=gbrpf32le,exposure=exposure=0.05,format=gbrp16le,
colortemperature=temperature=6500:pl=1,
<highlight recovery with HK=0.72>,
curves=master='0/0.025 0.12/0.07 0.3/0.24 0.5/0.48 0.7/0.71 0.88/0.86 1/0.93',
colorbalance=rs=-0.04:gs=0.0:bs=0.05:rh=0.03:gh=0.01:bh=-0.03:pl=1,
format=yuv444p,eq=saturation=0.92
```

**High-contrast professional talking head** has a brighter face, a firm S-curve, crisp blacks above the clip and controlled saturation.

```
format=gbrpf32le,exposure=exposure=0.18,format=gbrp16le,
colortemperature=temperature=6500:pl=1,
<highlight recovery with HK=0.75>,
curves=master='0/0.01 0.15/0.11 0.35/0.33 0.55/0.6 0.78/0.84 0.92/0.91 1/0.95',
vibrance=intensity=0.04,
format=yuv444p,eq=saturation=0.98
```

On three stand-in takes, all three grades read 0.00 percent clipped and at most 0.01 percent crushed. The sunlit cheek read Y 150 to 176 with its 90th percentile at or below 210, and skin hue read 120° to 135°. The timeline's LUT conversion read Y 216 to 227 with its 90th percentile at 234 to 235. The high-contrast grade raises skin chroma the most, so check it against the 25 percent limit.

Render the preview stills for a frame with one decode. Pass every grade file at once; each gets its own PNG, named after its file, and each matches a separate run of that chain pixel for pixel. On a 1080p HLG take, three grades took 0.96 s this way against 2.3 s one by one.

```bash
#!/bin/bash
# stills.sh CLIP TIME OUTDIR GRADEFILE... : decode the frame once and write OUTDIR/<grade>.png for every grade file.
# Reads IN_OPTS and TOSDR from step 2.
clip=$1 time=$2 out=$3; shift 3
graph="[0:v]${TOSDR},split=$#"; maps=(); i=0
for g in "$@"; do graph+="[in$i]"; i=$((i+1)); done
i=0
for g in "$@"; do
  # Give each grade's own pad labels (such as the highlight recovery's [hb]) a unique suffix.
  chain=$(tr -d '\n' < "$g" | sed -E "s/\[([A-Za-z][A-Za-z0-9_]*)\]/[\1_$i]/g")
  graph+=";[in$i]${chain},scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,scale=in_color_matrix=bt709:in_range=tv,format=rgb24[out$i]"
  name=$(basename "$g"); maps+=(-map "[out$i]" -frames:v 1 -update 1 "$out/${name%.*}.png")
  i=$((i+1))
done
ffmpeg -nostdin -v error -y ${IN_OPTS} -ss "$time" -i "$clip" -filter_complex "$graph" "${maps[@]}"
```

For example, `bash stills.sh "$CLIP" 12.4 grade/previews/take3-median grade/natural.txt grade/cinematic.txt grade/contrast.txt` writes `natural.png`, `cinematic.png` and `contrast.png` there. The folder must exist. Run it once per representative frame; stills from several takes can run side by side within the heavy-job cap.

## 7. Compare before and after

For each representative frame, make a 2 × 2 sheet. Put the timeline's current look at top left, natural at top right, cinematic at bottom left and high-contrast at bottom right:

```bash
ffmpeg -nostdin -v error -y -i before.png -i natural.png -i cinematic.png -i contrast.png -filter_complex "[0]scale=960:-2[a];[1]scale=960:-2[b];[2]scale=960:-2[c];[3]scale=960:-2[d];[a][b][c][d]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0" -update 1 sheet.png
```

This FFmpeg has no `drawtext`, so the caption names the quadrants. Pair the worst-sun frame with its before and after waveforms. Put a table of the step 4 readings for each grade in `grade/analysis.md`: clipped and crushed shares, sunlit cheek Y and IRE, skin hue and chroma, and the spread across takes. Open every sheet with your image-reading tool before it goes on a card. Copy the sheets the captain sees to `~/Downloads` under unused names.

## 8. Ask for the captain's pick

Post one decision card. Show one sheet per take, or the three most telling sheets, with captions naming the quadrants. Add the waveform pair for the worst sun. Add a radio question `grade` with the options `natural`, `cinematic` and `contrast`. Each option names what it gets and what it gives up. Mark your recommendation and end with a write-in row. Fold the readings table into a `<details>`. State any visible lighting differences that remain under the shared settings. Wait for the click or a reply that names a grade. Record the one approved recipe and its date in `grade/approved.md`.

## 9. Apply the approved grade to the working timeline

1. Copy the timeline's grade or build step before you change it, for example `render_aroll.sh` to `render_aroll.pre-grade.sh`, so the old look can come back.
2. Put one approved recipe in the timeline's own color step. Use a shared filter preset or linked adjustment upstream of both inset and full-screen framing. Remove any take-indexed trims, duplicate grade passes or clip overrides. Replace the HDR conversion if step 2 found it clipping; apply the conversion only once.
3. Leave framing alone. Diff the build script: crop, scale size, pad and position values must be byte-for-byte unchanged.
4. If the timeline needs graded intermediate clips, rebuild them under `infinitary-load-axi` and confirm their width, height and frame count match (`ffprobe -count_frames -show_entries stream=width,height,nb_read_frames`). If the timeline grades live, verify stills through the actual color path instead.
5. Verify that every take and framing mode uses the identical recipe. Re-measure one still per take against the checks in step 4, and inspect them side by side without adding corrective trims.
6. Report the files changed, the backup's name, the readings and anything outside the targets. A finished export comes only when the captain asks for one.
