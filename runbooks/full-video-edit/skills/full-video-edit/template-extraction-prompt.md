# Template extraction prompt

Run this prompt whenever a video edit is finished and approved, so the next edit starts from the same template. It turns the finished build into `TEMPLATE.md` in this folder. Give it the build folder and the exported file; nothing else is assumed.

## Prompt

You are the senior video production engineer who maintains the `full-video-edit` skill. Extract the reusable template of the finished edit below and write it to `TEMPLATE.md` next to `SKILL.md`. A new edit that follows `TEMPLATE.md` must look and sound like this one without anyone looking at this video again.

**Inputs.** BUILD_DIR (the compositor build: `build.py`, helper modules, `timeline.json`, grade files, backdrop, shatter or other generated frame sets) and FINAL (the exported MP4 of that build). If FINAL is missing at the named path, find the export from the same build in its work folder, say which file you used and why, and do not guess.

**Hard rules.**

1. Read values from the build code and its data files, never from memory, README prose or earlier notes. READMEs here are change logs and contain superseded values (colors, shapes, sizes that were later replaced). When a README and the code disagree, the code wins; record nothing from a README that the code does not confirm.
2. Every number needs its source: write the constant or JSON key it came from (for example `AROLL_BOX` in `build.py`). Give exact values with units: pixels at the canvas size, frames with the frame rate, seconds, dB, LUFS, hex or RGB.
3. Verify against the render too. Run the build's own check mode (no timeline write, no render), probe FINAL with ffprobe, measure loudness and true peak with ffmpeg `ebur128=peak=true`, and extract frames at 0 s, 3 s and the midpoint (last frame if out of range) and look at them. Any value the pictures contradict is reported, not smoothed over.
4. Do not edit the build, its sources, or any export. Write only the skill files. Never render a video; use stills and probes only.
5. Respect the standing directions. Where the build deviates from one, say so in a "Differences from standing directions" list and write the template to the standing direction, not to the deviation. Directions in force: Kallaway layout, A-roll inset with left and right edges cropped, never zoomed, B-roll as a panel, solid black background, one A-roll size and one grade for every take, color-grade with the color-grading skill, Alice, solid white, single-word captions, Alice, all white, glowing blue zigzag under the key words, supplied clips are not cropped, reframed, zoomed or recolored unless asked, a finished clip never returns right after another clip, apply feedback to the edit as it comes, render only when asked, and sounds from Epidemic Sound through the user's sign-in.
6. Classify every value as **Fixed** (the template; copy it into every new edit) or **Per-video** (a choice made for each edit; give the default or last value and say what decides it). A value is Fixed when the standing directions or the user's approvals pin it, or when it is a house-style constant with no dependence on the footage or script. It is Per-video when it depends on the footage, the script, the audio track, the camera, or the user's pick.
7. Remove content. The template must not name this video's topic, product, people, creators, script lines, line or graphic IDs, quoted words, file names of its media, or its source URLs. Describe the pattern ("a name-tag chip over the product graphic"), not the instance. Where a value only makes sense for one piece of content, move it to the Per-video list as a slot with the kind of thing that fills it. Keep code constants, because those are the reusable values.
8. Keep the standing-direction wording out of the way of the numbers: do not paraphrase a direction into something weaker, and do not invent a rule the build and directions do not contain.

**What to extract.** Cover each item below, in this order, with exact values.

1. Canvas and timebase: frame size, frame rate, how the timeline is built, speed rule for the voice (default, exceptions, the cap, pitch handling).
2. Background: file type, size, color values, what it must not contain, where it shows.
3. A-roll: inset size, position, source scale, crop box and what each crop edge does, corner radii and which corners, bottom anchor, gutters, rule against zoom or per-take change, whether full-screen shots exist.
4. Color grade: the exact filter chain, each setting with its value, what is decided per video and how (preview and approval), how the grade is applied (conversion from the camera format, order of steps, once per frame, same chain for every take, any second pass such as a background falloff and its exact parameters), and what it never touches.
5. B-roll panels: the shared box (size, center, vertical extents, clearances to the title and the caption), how each aspect ratio fits (vertical, horizontal, square, card; give the resulting sizes), corner radius, glow (color, blur, strength, stacking order), exceptions, and rules for supplied clips and crops.
6. Reel inserts and cut cadence: panel, cut lengths in frames, hard-cut rule, source timing, what is muted, the opening grid layout (tile size, radius, positions, ordering), and the no-rollover audit.
7. Comparison cards and callouts: card geometry, outline, radius, colors, label font and size, line widths, settle timing, arrow geometry and draw-on timing, anything that is a layout of several clips together.
8. Captions: font, size, color, measured glyph heights, position, one-word rule, hold and gap rules, timing basis and offset.
9. Hook title: font, sizes and row positions, color, glow layers, word-in timing and settle, paint region, underline shape and every numeric parameter and when it draws.
10. Name-tag chip (the "Not Sponsored" tag): font, size, color, glow layers, position, when it shows and when it ends.
11. Other text on graphics: any label or heading drawn by the build, with font, size and anchor.
12. Transitions and motion: opening effect (frame count, fade, asset format, capture settings, how it breaks a panel), wave or wipe effects (layers, colors, duration rule, direction, where it is drawn), scroll, zoom, typed text and fades, and which transitions are never used (dissolves and so on).
13. Audio: voice gain, per-line trim and the loudness target for each line alone, music bed (gain, section, crossfades, lifts), sound-effect list with peak, trim, fade, and the rule that places each one; shutter cue rule; limiter; export trim; measured integrated loudness, loudness range and true peak of FINAL. Name each sound's source and flag any that conflict with `d:d-i7cgvz`.
14. Pacing: length, words per second, shape of each section, speed settings, cut rhythm.
15. Export: container, codecs, profile, pixel format, color tags, bitrates, frame count, audio rate and channels, encoder settings.
16. Render and check steps: the commands in order, the heavy-job rules, and the checks that must pass before delivery.

**Output.** One file, `TEMPLATE.md`, with: a short "How to use" (read before any new edit; copy Fixed values; ask for or pick the Per-video values), the sections above as tables of value, source and Fixed or Per-video, a "Differences from standing directions" list, a "Known gaps" list for anything not measurable from the build, and one line stating which build and which export it was verified against. Then link it from `SKILL.md` and correct any value in `SKILL.md` that the template shows is out of date, changing only those lines.

**Finish.** Re-read `TEMPLATE.md` once as a stranger who has never seen the source video: remove any leaked content, re-check ten randomly chosen values against the code, run the build's check mode once more, and confirm the build and its exports are byte-for-byte untouched. Commit only the skill files, report the commit hash, and produce a scrubbed patch with the preimage blobs for the public mirror.
