# Edit template (from the last finished edit)

Read this before any new whole-video edit and follow it unless the user says otherwise. It records how the last approved edit was built, so every new edit starts from the same look, sound and pacing.

- **Fixed** values are the template: copy them as written.
- **Per-video** values depend on the footage, script, camera, audio track or the user's pick: choose them for each edit, starting from the value shown.
- The "Source" column names the build constant or data key the value was read from (`build.py` unless stated). All pixel values are at 1080 × 1920 and all frame values at 30 fps.
- Verified against: the finished compositor build and its 1,133-frame export (H.264, 37.767 s), by reading the build code, running its own check mode, probing the export, measuring its loudness and looking at frames at 0 s, 3 s and the midpoint. READMEs and change logs in the build were not trusted where they disagree with the code.
- Standing directions that bind this template: Kallaway layout, caption style, hook-title style, supplied clips left unedited, no clip rollover, render only on request, and sounds from Epidemic Sound. Where this file and a direction differ, the direction wins; see "Differences from standing directions".
- Re-extract this file with `template-extraction-prompt.md` after the next approved edit.

## 1. Canvas, timebase and draw order

| Item | Value | Source | Type |
|---|---|---|---|
| Frame size | 1080 × 1920 (9:16) | `W, H` | Fixed |
| Frame rate | 30 fps, constant | `FPS` | Fixed |
| Voice speed | 1.2× default, pitch preserved with `atempo` | `make_timeline`, `atempo` | Fixed (cap +20%, `d:d-gk25um`) |
| Slower lines | 1.1× on the densest lines (3 of 10 in the last edit) | `SLOW` | Per-video |
| Removed lines | Whole lines can be dropped; later frames close up | `REMOVED` | Per-video |
| Length | About 38 s, 1,133 frames | `timeline.json` `frames` | Per-video |

Draw order, bottom to top, on every frame (`compose()`): solid black background, then exactly one of: reel or graphic panel, hook grid, callout clip, comparison card, sea-style wave composite; then hook title; then name-tag chip; then A-roll inset; then the one-word caption; then the opening shatter frames (first 39 frames only). The glow sits under its panel; the title, chip, A-roll and caption paint on top of every B-roll.

## 2. Background

| Item | Value | Source | Type |
|---|---|---|---|
| File | RGB PNG, 1080 × 1920, every pixel (0, 0, 0) | `black.png`, `backdrop()` | Fixed |
| Content | Solid black: no gradient, dots, texture, vignette or icons | `d:d-z2aiog` | Fixed |
| Loader check | Refuses any file that is not an RGB PNG at 1080 × 1920 | `backdrop()` | Fixed |

## 3. A-roll (the bottom talking video)

| Item | Value | Source | Type |
|---|---|---|---|
| Layout | Horizontal take, inset, on the bottom for the whole video, talking-only moments included; no full-screen A-roll shots | `talking_to_camera == []`, `check()` | Fixed |
| Source raster | Take is decoded and scaled to 1080 × 608, once | `INSET_RASTER` | Fixed |
| Crop box | `(108, 54, 1048, 608)`: left 108 px and right 32 px trimmed so the nose sits on the canvas centerline; top 54 px trimmed to clear the highest hair; bottom kept | `AROLL_BOX` | Left and right: Per-video (centered on the nose across all takes). Top: Per-video, only because the user asked to trim above the hair |
| Panel size | 940 × 554 | `AROLL_WIDTH`, `AROLL_HEIGHT` | Fixed width; height follows the top crop |
| Position | Left x = 70, top y = 1366; side gutters 70 px; the bottom edge is the frame bottom | `layout()['origin']` | Fixed |
| Corners | 40 px radius on the top two corners only; bottom corners square | `top_radius`, `corners(..., top_only=True)` | Fixed |
| Same on every frame | One crop, one size and one position for every take; no zoom into the face, tracking, reframing or per-take brightness or color fix | `check()` asserts `aroll == layout()` | Fixed |
| Source format of the last edit | 1920 × 1080 HEVC 10-bit HLG phone clips, 30 fps, stored rotated −180° | take probe | Per-video |

## 4. Color grade

One grade, applied to every A-roll take, chosen once from three preview grades with the `color-grading` skill and approved by the user. Never match brightness or color by take; real lighting differences stay.

How it is applied, per frame, in this order (`grade_source.grade_frame` then `compose()`):

1. VideoToolbox hardware decode, then `scale_vt=color_matrix=bt709:color_primaries=bt709:color_transfer=bt709` (HLG to SDR BT.709 tone map, replaces any LUT; never apply both).
2. `hwdownload,format=p010le`, then `hflip,vflip` to bake in the camera's −180° display matrix (decoder run with `-noautorotate -display_rotation:v:0 0`). Per-video: only for phone clips with that matrix.
3. The shared recipe filter from `grade/approved.json` (below).
4. `scale=1080:608:flags=lanczos` with BT.709 tv range in and out, `format=yuv420p`, then to `rgb24`.
5. Soft-background falloff on the graded RGB, before the crop (section below).
6. Crop to the A-roll box. The grade never changes framing.

| Setting | Value | Type |
|---|---|---|
| Recipe name | "High contrast" | Per-video pick |
| Exposure | `exposure=0.085` (+0.085 EV) on `gbrpf32le` | Per-video (tuned to the shoot, same for all takes) |
| White balance | `colortemperature=temperature=6500:pl=1` | Per-video |
| Tint | `colorbalance=gm=0.0100:pl=0` (+0.01 green midtones) | Per-video |
| Highlight gain | Highlights split off as a blurred luma mask (`curves=all='0/0 0.55/0 0.90/1 1/1'`, `gblur=sigma=25`), blended with `maskedmerge` from a 0.750 gain copy (`colorchannelmixer=rr=0.750:gg=0.750:bb=0.750`) | Structure Fixed; 0.750 Per-video |
| Master curve | `curves=master='0/0.018 0.09/0.060 0.27/0.239 0.49/0.536 0.70/0.747 0.88/0.885 1/0.95'` | Per-video (approved with the preview) |
| Vibrance | `vibrance=intensity=0.025` | Per-video |
| Saturation | `eq=saturation=0.950` after `scale=out_color_matrix=bt709:out_range=tv,format=yuv444p` | Per-video |

Full filter string, `grade/approved.json` `filter`:

```
format=gbrpf32le,exposure=exposure=0.085,format=gbrp16le,colortemperature=temperature=6500:pl=1,colorbalance=gm=0.0100:pl=0,split=3[hb][hd][hm];[hd]colorchannelmixer=rr=0.750:gg=0.750:bb=0.750[hdk];[hm]colorchannelmixer=rr=.2126:rg=.7152:rb=.0722:gr=.2126:gg=.7152:gb=.0722:br=.2126:bg=.7152:bb=.0722,curves=all='0/0 0.55/0 0.90/1 1/1',gblur=sigma=25[hmk];[hb][hdk][hmk]maskedmerge,curves=master='0/0.018 0.09/0.060 0.27/0.239 0.49/0.536 0.70/0.747 0.88/0.885 1/0.95',vibrance=intensity=0.025,scale=out_color_matrix=bt709:out_range=tv,format=yuv444p,eq=saturation=0.950
```

Soft-background falloff (`face_separation.py`, `FACE_SEPARATION = {look: soft-background, stage: graded-rgb-before-crop}`), Fixed once the user approves it for the grade; it applies to every take, never tracks or blurs:

- Center is untouched; outside it the RGB eases down to at most 18% darker (periphery multiplied by 0.82).
- Distance is elliptical on the uncropped raster: `sqrt(((X+0.5)/W-0.535)^2/0.245^2 + ((Y+0.5)/H-0.34)^2/0.56^2)`.
- Ramp: `clip((distance-0.42)/0.56, 0, 1)`, smoothstep `t²(3−2t)`, applied with `maskedmerge`.
- It does not touch the canvas, B-roll, captions or audio. If the user has not approved it for a new video, ask at the grade preview; do not add other photo edits.

## 5. B-roll panel (above the A-roll, on the black)

One shared box, every B-roll scales to the largest size that fits it with its aspect ratio kept (contain, up or down, never stretched; `paint_inset`).

| Item | Value | Source | Type |
|---|---|---|---|
| Box | 820 wide × 920 tall, centered horizontally, center y = 816, so it spans y 356 to 1276 | `BROLL_PANEL`, `BROLL_CENTER_Y` | Fixed |
| Corner radius | 16 px on all four corners (18 px for the callout clip) | `BROLL_PANEL['radius']`, `kallaway_highlights.PANEL` | Fixed |
| Clear space above | Starts below the hook-title area, which ends at y 354 | `HOOK_Y + HOOK_HEIGHT` | Fixed |
| Clear space below | Must end above the caption limit y 1284 (A-roll top 1366 − 18 gap − 64 type) | `caption_limit` | Fixed |
| Vertical (9:16) source, 1080 × 1920 | Fills height: about 518 × 920, x 281 to 799 | computed from the box | Fixed rule |
| Horizontal (16:9) source | Fills width: about 820 × 461, centered at y 816 | computed | Fixed rule |
| Square source | 820 × 820 | computed | Fixed rule |
| 1080 × 1200 generated card | About 820 × 911 | computed | Fixed rule |
| Small sources | Enlarged to the box, not left at native size | `paint_inset` | Fixed |
| Wide call-to-action card | 900 × 505, center y 778, with its own heading above (see section 11); the one panel allowed past 820 | `6.2` panel | Per-video (only for a final comment or call-to-action card) |
| Glow | Faint white halo behind every panel: the panel's rounded shape, Gaussian blur 16 px, strength 0.42, colour `#ffffff`, padded 3× blur so it is not clipped; painted under the panel | `BROLL_GLOW`, `glow_mask` | Fixed |
| Never | Expand B-roll to the whole canvas, cover the caption, or cross into the hook-title area; `check()` fails any panel that does | `check()` | Fixed |
| Crops of supplied clips | A `source_box` is applied only to remove padding baked into a generated graphic, or when the user asks. Supplied clips are used whole | `source_box` | Per-video, default none |

Every frame carries one B-roll layer above the A-roll; the compositor check fails any frame from the first panel onward without one.

## 6. Reel inserts, opening grid and cut cadence

| Item | Value | Source | Type |
|---|---|---|---|
| Insert layout | One at a time in the shared box (section 5); video only, reel audio muted | `make_reel_inserts`, `audio: False` | Fixed |
| Cuts | Hard cuts only: no dissolve, no added zoom; source plays at 1× from its own frame | `reel_time` | Fixed |
| Burst cut length | 5 frames (0.167 s) per swap, final cut of a burst about 21 frames (0.7 s) | reel-insert spans in `timeline.json` | Per-video (start from 5 / 5 / 5 / 21) |
| Snap | Boundaries snapped to whole frames and to spoken beats; do not speed up the reels | `source_timebase` | Fixed |
| Camera shutter | One short shutter on the first visible frame of every cut into a reel or grid; none on cuts that are hidden or cut away from a reel | `make_reel_shutter_cues` | Fixed |
| Shutter level | Peak −23 dB (full 0.100 s trim); −25 dB if the visible span is shorter; trim 0.100 s max; fade-out min(0.020 s, trim/5); starts 0.168 s into the file | same | Fixed |
| No rollover | A finished clip never returns right after another clip; audit every frame's visible layer after any change | no-clip-rollover rule | Fixed |
| Hold to line end | A graphic that runs out before its line ends holds its last frame instead of showing an empty panel or another clip | `HOLD_TO_LINE_END` | Per-video |

Opening grid (`hook-grid.json`), spans the 31 frames after the opening effect; five video-only tiles, each fitted into its box with the normal contain rule, radius 12, with the shared glow, no overlap:

| Tile | Center (x, y) | Box |
|---|---|---|
| 1 | (415, 516) | 230 × 288 |
| 2 | (665, 516) | 230 × 288 |
| 3 | (415, 816) | 230 × 288 |
| 4 | (665, 816) | 230 × 288 |
| 5 | (540, 1116) | 230 × 288 |

Row counts are 2, 2, 1; tiles sit inside x 130 to 950 and between the title area and the caption limit. The reel source, crops and which tile ping-pongs are Per-video; the geometry is Fixed.

## 7. Callouts and multi-clip layouts

Style used to call out a part of a full-frame clip (`kallaway_highlights.py`):

| Item | Value | Type |
|---|---|---|
| Panel | Clip fitted in the shared box, radius 18 | Fixed |
| Highlight color | Warm gold `ACCENT = (255, 213, 117)`; dark `DARK = (17, 14, 24)` | Fixed |
| Box outline | Two rounded rectangles: dark, radius 15, width 10; gold inside it, radius 13, width 5 | Fixed |
| Settle | Box starts 17 px larger and shrinks to size over 5 frames with a cubic ease | Fixed |
| Label chip | Left of the clip: rounded rectangle radius 14, fill dark, gold outline width 3, text 32 px Helvetica Neue Bold (`HelveticaNeue.ttc` index 1) colour (255, 247, 225), 21 px gap from the clip, 30 px of padding | Fixed |
| Connector | Line from chip to box, dark width 9 under gold width 4 | Fixed |
| Callout boxes and labels | Normalized `(x0, y0, x1, y1)` boxes on the source and their label words | Per-video |
| Timing | Each callout starts on a caption anchor word; minimum 18 frames | Per-video |

Clip fan-out layout (`copy_style.py`): a lead clip in the center (330 × 300 at (540, 816)) with four example clips (330 × 240 each) above, right, below and left, gap 58 px, all radius 16 with glow, panels fitted with contain. Each example is linked to the lead by a white arrow, revealed on a cue word after the lead has been shown.

Arrow (`copy_style._arrow`): white, shaft 6 px wide, head a filled triangle 18 px long and 18 px wide (±9 px), drawn on over 3 frames, leaving the lead's edge by 8 px and stopping 8 px before the target. Same arrow in the side-by-side comparison card.

Side-by-side comparison card (`unique_ideas.py`), clip left, own video right, linked by an arrow:

| Item | Value | Type |
|---|---|---|
| Left card | 360 × 570 card at (130, 564), black, outline `#3c3c3c` 2 px, radius 16; clip 336 × 546 at center (310, 849), radius 10 | Fixed |
| Right card | 360 × 570 at (584, 564), black, outline `#3c3c3c` 2 px, radius 16, inner margin 12 px | Fixed |
| Right content | Square B-roll on top (width 336, radius 10), then the A-roll shrunk to the same width with 10 px top corners, flush to the bottom margin: face cam at the bottom, B-roll on top | Fixed |
| Arrow | White arrow from (500, 849) to (574, 849), same arrow style | Fixed |
| Clips used | The two sides' content and when they appear | Per-video |

## 8. Captions

| Item | Value | Source | Type |
|---|---|---|---|
| Font | Alice Regular (`captions-sound/fonts/Alice-Regular.ttf`) | `ALICE` | Fixed |
| Size | 64 px, measured cap height 41 px, x-height 29 px (check tolerance ±1 of 40 and 30) | `font('caption')`, `check()` | Fixed |
| Color | Solid white `#ffffff`, no stroke, no shadow | `caption_style` | Fixed |
| Words | One word at a time | `check()` asserts one word per event | Fixed |
| Position | Centered horizontally; bottom of the glyph box 18 px above the A-roll top, so at y 1348 | `text(..., y-18, bottom=True)` | Fixed |
| Timing | Word start and end from the word-level transcript, shifted 0.054688 s earlier; short gaps inside a line (under 9 frames) are held through so words abut | `SHIFT`, `make_timeline` | Fixed |
| Line mapping | Each caption time is remapped through its line's speed change | `remap` | Fixed |
| Transcript tool | Faster Whisper or Cohere Transcribe 2 is the project's tool; stop and name it if missing, never substitute or install | project rule | Fixed |

## 9. Hook title

Shown on the first line, from the first frame of the edit through the end of that line; all measures from `build.py`.

| Item | Value | Type |
|---|---|---|
| Rows | Two: a first row in Alice 65 px (cap height 41 px, top of glyphs at y 150) and a larger second row in Alice 98 px (ascender about 74 px, top at y 211); both centered | Fixed layout; words Per-video |
| Color | Solid white `(255, 255, 255)` throughout; no yellow, no circle | Fixed |
| Glow | White: blur 17 px at 0.55 strength, plus blur 5 px at 0.70 strength | Fixed |
| Words in | Each word appears at its exact final position on its own caption start frame, with a 3-frame opacity settle (fill 220, 242, 255 on the first three frames) | Fixed rule |
| Paint region | y 118 to 354 (236 px tall), above the B-roll box | Fixed |
| Underline | Hand-drawn zigzag under the key words (the second row), color `#50aaff`, stroke 3 px, centre line top y 315 (stroke centre at y 316.5), peaks ±4 px, step 12 px between a peak and the next trough, spans the second row's text from its left edge to the right edge of its last word | Fixed |
| Underline glow | Saturated blue `(20, 110, 255)`: blur 14 px at 2.4 strength and blur 5 px at 2.2 strength | Fixed |
| Underline draw | Draws left to right with ease-out over 12 frames (0.4 s), starting on the first frame of the last title word | Fixed |
| Underline target | The key words (second row) | Per-video |
| Settings checked | Title and underline are re-derived from the captions by `check()` and must match | Fixed |

## 10. Name-tag chip ("Not Sponsored")

| Item | Value | Source | Type |
|---|---|---|---|
| Text | `Not Sponsored` | `sponsorship_tag` | Per-video (use only when it applies) |
| Font | Alice 66 px, white | `font('sponsorship_tag')` | Fixed |
| Position | Centered horizontally; top of the glyph box at y 232 | `top_px` | Fixed |
| Glow | White: blur 22 px at 1.2 strength, then blur 8 px at 1.6 strength, then the text | `compose()` | Fixed |
| Starts | One frame after the product-logo scale-up cue | `first_logo` | Per-video (the moment the product is shown) |
| Ends | At the end of the product-landing graphic | `landing['frames'][1]` | Per-video |
| Layer | Above B-roll, below the A-roll and caption | draw order | Fixed |

## 11. Other drawn text

| Item | Value | Type |
|---|---|---|
| Call-to-action heading | Helvetica Neue Bold 61 px, white, centered, bottom 31 px above the wide card; measured cap height 44 px | Fixed style; words Per-video |
| Redrawn username in a comment card | Helvetica Neue Bold 37 px, ink matched to the card | Per-video |
| Typed prompt text | Helvetica Neue 46 px `#f4efff` in a rounded composer (fill `#211b39`, outline `#504476`, radius 32), 3 frames per typed prompt, cursor `#a99bff` | Per-video |
| Graphic card color | Dark `(9, 8, 17)` / `#090811` card background used when a graphic is repainted | Fixed |
| Type sizes in sourced graphics or UI | Left as supplied; never resize them | Fixed |

## 12. Transitions and motion

| Item | Value | Type |
|---|---|---|
| Opening shatter | 39 frames (1.3 s) of transparent RGBA frames, 1080 × 1920, played over the first 39 frames of the edit; nothing is added to the start. The glass screen is the portrait B-roll panel (518 × 920, center y 816) and it breaks the first frame of the opening clip; shards fly over the title, captions and A-roll, return, and the last 7 frames fade into the same still in the panel | Fixed |
| Shatter paint | Shatter drawn last; opacity ramps `(39 − f) / 8` over the last 7 frames; the panel clip is held on its first frame from frame 32 | Fixed |
| Shatter capture | Stage 1080 × 1920, black background, transparent canvas, still image as the video, `fitHeight 1.0`, `fitWidth 2.089`, `lookOffsetY -0.157`, caption hidden | Fixed |
| Shatter source image | A first frame of the opening clip | Per-video |
| Wave wipe | Three illustrated layers sweeping over the layout, supersampled 2×: bodies `#2379bf`, `#1386a8`, `#155991`; outline `#0a375e` 6 px; foam `#f1fcff`, `#91e5f5`, `#75cdef` (7 px, then 5 px); current lines `#53b6df`, `#41bcd3`, `#307db7` (4 px); layer offsets 0, 274, 550 px, repeat length 416 px, vertical bob 12 px at 1.24 cycles/s, rises from 83.5% of the height to above the top | Fixed |
| Wave span | Starts on the first frame of its trigger word and ends on the last frame of the last word of its phrase; 29 frames in the last edit | Per-video |
| Wave direction on multi-clip layouts | Left to right over the whole layout (region rotated 90°, drawn, rotated back), spanning from the top of the top panel to the bottom of the bottom panel | Fixed |
| Scroll | A scrolling grid with a camera push-in on one tile until it fills the B-roll panel at the end of the line; other tiles fade over the second half | Per-video |
| Fades | Settle fades are 3 frames; a stills thumbnail fades in over 3 frames | Fixed |
| Never | Dissolves, cross-fades between reels, added zooms on reels, a clip returning after another clip | Fixed |

## 13. Audio

Voice is measured per line, then the mix is limited and trimmed. The mixer is `records/full-video-edit/mix_timeline_audio.py`, driven by the same `timeline.json`.

| Item | Value | Source | Type |
|---|---|---|---|
| Voice chain | Take segment, `atempo` to the line's speed, per-line trim, pad to frame length, concat, then +10.3 dB overall | `voice_gain_db` | Fixed method; dB values Per-video |
| Per-line voice level | Each line's voice alone lands on −14.4 LUFS (measured −14.3 to −14.5) | `VOICE_TRIM_DB` | Fixed target; trims Per-video |
| Per-line trims in last edit | −3.3 to +2.5 dB | `VOICE_TRIM_DB` | Per-video |
| Final integrated loudness | −14.4 LUFS, loudness range 2.4 LU | `ebur128` on the export | Fixed target |
| True peak | −1.0 dBFS | `ebur128=peak=true` | Fixed target |
| Limiter | `alimiter` limit 0.89 linear, `level=disabled`, `latency=1`, then a uniform −0.2 dB export trim | `limiter_linear`, `--trim-db` | Fixed |
| Music | A licensed track, volume −23.3 dB, one section looped once with a 1.2 s crossfade, 1.5 s loop crossfade, no fades at the ends, a +5 dB lift (0.5 s ramps) over a quiet stretch | `audio.music` | Per-video: file, section, gain, lifts (balance to hold the voice at −14.4 LUFS) |
| Music source | Use music the user supplied or cleared; never fetch protected music | skill rule | Per-video |
| Shutter cues | Section 6; one per visible cut into a reel | `make_reel_shutter_cues` | Fixed |

Sound effects (Fixed rule, sounds Per-video; sources must come from Epidemic Sound per the sound rule, see differences):

| Cue | Peak | Trim | Fade out | Placement rule |
|---|---|---|---|---|
| Impact (whoosh) | −14 dB | 2.0 s | none | Product logo scale-up moment |
| Camera shutter (flash through frames) | −10 dB | none | none | Frames-flash marker in a graphic |
| Tongue click | −10 dB | none | none | Highlight-marker cue word |
| Wave (sea) | −20 dB | 4.0 s | 1.0 s | First frame of the wave's trigger word |
| Metallic ding (money clink) | −12 dB | 3.0 s | 1.2 s | The file's audible hit is 0.36 s in, so start it `round(0.36 × 30) = 11` frames before the graphic pop it should land on |
| Glass shatter (opening) | −17 dB | 1.3 s | 0.15 s | Frame 2, on the first crack of the shatter |

Each cue is normalized to its listed peak, delayed to its frame, and never allowed inside a reel span that hides it. Sound-only changes reuse the verified picture and mux with `-c:v copy`.

## 14. Pacing

| Item | Value | Type |
|---|---|---|
| Length | About 38 s for a 10-line script | Per-video |
| Speech density | 155 words over 37.77 s, about 4.1 words per second | Per-video |
| Speed | 1.2× normal, 1.1× on dense lines; never above +20% | Fixed cap |
| Opening | Shatter over the first 39 frames, then a five-tile grid (31 frames), then a burst of 5-frame reel swaps, then the first line's reactions, hard cut into the next line at 130 frames (4.33 s) | Per-video content, Fixed shape |
| B-roll rhythm | A new B-roll or a clear change roughly every 1 to 4 s; a panel is always present above the A-roll | Fixed |
| Graphic length | 1 to 5 s each (30 to 140 frames); a graphic is cut to its line | Per-video |
| Per-line sections | Hook, lock-in, body, rehook, repeating body and rehook until the payoff | Fixed |

## 15. Export

| Item | Value | Type |
|---|---|---|
| Container | MP4, `+faststart` | Fixed |
| Video | H.264 High, yuv420p, 1080 × 1920, 30 fps constant, BT.709, tv range; libx264 `medium`, CRF 18, 3 encoder threads (more threads change the bits); about 3.8 Mbit/s on the last edit | Fixed |
| Audio | AAC-LC, 48 kHz, stereo, 192 kb/s | Fixed |
| Duration check | Frame count × 1/30 s; audio and video durations equal (37.767 s on the last edit) | Fixed |
| Output names | Each render is a new version with its exact parameters; never overwrite; deliver to unused paths in `~/Downloads` | Fixed |

## 16. Render and check steps

Render only when the user asks; until then apply feedback to the editable timeline and show stills.

1. Build check, no write: `python3 -B build.py --check` from the build folder, with `PYTHONPATH` at the workspace runtime's `site` folder. It checks every range, crop, input, font metric, cue map and caption spacing. Add `--write-timeline` only when the timeline must change.
2. Stills: `python3 -B build.py --preview-dir DIR`. Inspect frames at 0 s, 3 s and the midpoint, plus joins and caption edges.
3. Heavy jobs: take a slot and run each through `infinitary-load-axi run --processors N --memory-mib M -- ...`; at most two heavy jobs at once, one if headroom is unknown. A cold picture pass needs about 6 processors and 6,144 MiB.
4. Picture: `python3 -B stream_render.py BUILD_DIR --out picture.mp4` from `records/full-video-edit/` (use `--hash FRAMES.md5` for a check pass). It refuses an existing path. The last edit's render took 31.1 s, 36.4 fps, 4 frames rechecked identical.
5. Sound: `python3 -B mix_timeline_audio.py BUILD_DIR mix.wav --takes TAKES_DIR --sounds SOUNDS_DIR`.
6. Mux: `ffmpeg -n -i picture.mp4 -i mix.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart final.mp4`.
7. Opening three seconds first (`--frames 0:90` for both the picture and the mixer; the mix trims to 144,000 samples per channel); stop for hook review before the full export.
8. Probe: ffprobe for codec, size, frame rate, pixel format, color tags and durations; full decode; no A/V drift.
9. Loudness: `ffmpeg -i final.mp4 -af ebur128=peak=true -f null -`: −14.4 LUFS and −1.0 dBFS true peak.
10. Look at frames at 0 s, 3 s and the midpoint (last frame if out of range) for clipped captions, dead frames, empty panels, a clip returning after another clip, and overlap with the title and caption.
11. After a script change, run `python3 -B -m unittest test_stream_render test_mix_timeline_audio`.

## Differences from standing directions

These are in the last edit, not in this template:

- The last edit's sound effects and music came from other sources than Epidemic Sound. The cue sounds listed above are what was used; a new edit takes each effect from Epidemic Sound in the task browser the user signs in to, never buying or starting a trial without asking.
- Some supplied reels carry a `source_box` crop in the opening grid, the fan-out layout and a few B-roll inserts. By the supplied-clips rule a new edit uses supplied clips whole unless the user asks; the crops are listed only as the geometry the edit used.
- The A-roll's 54 px top crop was added at the user's request to clear the hair. The default for a new edit is the left and right crop only, never zoom, with the top trim only if the user asks again.
- The soft-background falloff is part of the approved look; it is outside the "no other photo editing" line only because the user approved it. Ask again at the next grade preview.

## Known gaps

- the user's grade preview choice is recorded in the build only as the final filter string; the three previews are not in the build.
- Music loudness in LUFS is not stored; only its gain in the mix.
- The shatter effect's source project (a WebGL scene) lives outside the build; only the 39 captured frames and the capture settings above are in it. A new edit recaptures it with the settings above and a new still.
- The graphics are generated assets (the graphics folder next to the build); their motion design is inside their video files and is not described by code.
