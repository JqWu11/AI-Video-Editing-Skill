# AI Video Editing Skill

Agent skills for planning, editing, grading and critiquing short-form talking-head videos (Reels, TikToks, Shorts) with an AI coding agent and FFmpeg, plus a general skill for improving any workflow.

Each skill is a plain `SKILL.md` file with YAML front matter, so it works with Claude Code and other agents that read the same skill format. The skills are grouped as runbooks for Infinitary, a desktop app that runs a coordinating agent (the "first mate") and worker agents ("crewmates") for a person (the "captain"). Outside Infinitary, read "captain" as "the user".

## What's inside

| Skill | Folder | What it does |
| --- | --- | --- |
| `editing-preflight` | [`runbooks/video-editing-preparation/skills/editing-preflight`](runbooks/video-editing-preparation/skills/editing-preflight/SKILL.md) | Production-manager checklist run before any whole-video edit: reference analysis, script, footage, B-roll, sound, fonts and tools. Stops and waits for the user's explicit go-ahead. Carries the settled style rules (caption font and size, black background, inset A-roll, speaking pace). |
| `take-selection` | [`runbooks/video-editing-preparation/skills/take-selection`](runbooks/video-editing-preparation/skills/take-selection/SKILL.md) | Scores several recorded talking-head takes on a weighted rubric (delivery, naturalness, pacing, emphasis, clarity, face, picture) and picks the best take per script line. |
| `full-video-edit` | [`runbooks/full-video-edit/skills/full-video-edit`](runbooks/full-video-edit/skills/full-video-edit/SKILL.md) | The one-shot editing skill. Each worker builds one part of the edit (A-roll, B-roll, captions, sound, assembly, review or delivery) to a shared brief, with exact layout sizes for a 1080 × 1920 canvas and a fast reel-montage pattern. Includes `scripts/stream_render.py`, which renders a Python still-compositor build several times faster than calling its `compose()` frame by frame, with byte-identical frames. |
| `color-grading` | [`runbooks/video-color-grading/skills/color-grading`](runbooks/video-color-grading/skills/color-grading/SKILL.md) | Grades footage with the system FFmpeg: HDR (iPhone HLG) to SDR without clipping sunlight, frame and waveform measurements, three preview grades (natural, cinematic, high-contrast talking head), before and after sheets, then one shared grade applied to every A-roll take after approval. |
| `video-critic` | [`runbooks/video-critic/skills/video-critic`](runbooks/video-critic/skills/video-critic/SKILL.md) | Critiques a video against Kallaway's seven Idea Legos (topic, angle, hook, story structure, visual format, key visuals, audio) with a scored rubric and timestamped edit plan. Modes: QUICK, DEEP, COMPARE, BENCHMARK, RECHECK. |
| `script-edit-feedback` | [`runbooks/script-edit-feedback/skills/script-edit-feedback`](runbooks/script-edit-feedback/skills/script-edit-feedback/SKILL.md) | Line-edits a short-form script and writes `review.json`: every change names one principle from a fixed list and gives one sentence of why. |
| `rea-video-analysis` | [`runbooks/rea-video/skills/rea-video`](runbooks/rea-video/skills/rea-video/SKILL.md) | Runs the open-source [rea-video](https://github.com/JuneYaooo/rea-video) analyzer offline, in a network-denied sandbox, to break a reference video into shots, pacing and audio notes (`VIDEO.md` and `report.html`). |
| `github-repo-ingest` | [`runbooks/github-repo-ingest/skills/github-repo-ingest`](runbooks/github-repo-ingest/skills/github-repo-ingest/SKILL.md) | Clones and statically studies a GitHub repository as untrusted reference data and writes a ten-file analysis with full file accounting. |
| `repo-skill-loader` | [`runbooks/repo-skill-loader/skills/repo-skill-loader`](runbooks/repo-skill-loader/skills/repo-skill-loader/SKILL.md) | Finds a skill or tool in a repository that is already cloned locally, makes it available to the agent and verifies it works. |
| `improvement` | [`runbooks/improvement/skills/improvement`](runbooks/improvement/skills/improvement/SKILL.md) | Looks for big improvements to a project, workflow, script, skill or agent in two stages: a 100x faster and 100x better challenge, then, only if that finds nothing, a fixed second-look prompt. Presents each finding with its tradeoffs and how to benchmark it, and changes nothing without approval. |

Some runbooks also have a `guide.md`: instructions for the coordinating agent on when to start the skill and how to hand work out. [`runbooks/full-video-edit/guide.md`](runbooks/full-video-edit/guide.md) is the end-to-end plan for a whole edit.

`panels/` holds two small Infinitary side panels (React and TypeScript): `agent-usage`, which shows the agents' token spend and plan quota, and `daily-signal`, a daily priorities list. They only run inside Infinitary.

## How the video skills fit together

1. Analyze a reference video you want to learn from with `rea-video-analysis`.
2. Get script feedback with `script-edit-feedback`, then record your takes.
3. Send the final script with editing directions. `editing-preflight` checks everything is ready and runs `take-selection` on your takes. Nothing is edited until you confirm.
4. `full-video-edit` builds the edit. `color-grading` shows three preview grades, and the one you pick is applied to every A-roll take.
5. Review the export with `video-critic`, apply fixes, and recheck with its RECHECK mode.

## Install

With Claude Code, copy the skill folders into your personal skills folder:

```sh
git clone https://github.com/JqWu11/AI-Video-Editing-Skill.git
mkdir -p ~/.claude/skills
cp -R AI-Video-Editing-Skill/runbooks/*/skills/* ~/.claude/skills/
```

Or copy them into a project's `.claude/skills/` folder to use them in that project only. In Infinitary, each folder under `runbooks/` is a personal runbook (`runbook.json`, an optional `guide.md` and its `skills/`).

You need FFmpeg and ffprobe for grading and editing. `rea-video-analysis` needs your own setup of the upstream rea-video project; this repository does not include it.

## Built-in style choices

The editing skills encode one creator's settled style, so edit them to match yours:

- Captions: one word at a time, the Alice font, solid white, centered just above the A-roll.
- Layout: a completely black background, the talking-head A-roll as a rounded inset on the bottom with its sides cropped (never zoomed into the face), and B-roll as a rounded panel above it.
- One color grade shared by every A-roll take, with no per-take adjustments.
- Background music is instrumental at about -25 to -30 dBFS. Sound effects come from Epidemic Sound, which needs your own subscription.
- Speaking pace is tuned toward a reference creator's pace, with fast runs sped up by at most 20 percent and pitch preserved.

Some steps name Infinitary tools, such as `infinitary-load-axi run` for heavy renders and decision cards for approvals. In another agent, use your own way of limiting heavy jobs and asking for approval.

## What is not included

- No video, audio, footage, renders, reference videos or screenshots.
- No music or sound effects. Licensed sounds, such as Epidemic Sound tracks, stay with their licence holder.
- Not the rea-video source or its Python runtime. Get it from [the upstream project](https://github.com/JuneYaooo/rea-video).
- No personal scripts, voice or brand notes, or project-specific checklists.

## Video-critic reports

Follow the [video-critic report guide](runbooks/video-critic/skills/video-critic/references/reports.md) to format and save a critique. Run the [report checker](runbooks/video-critic/skills/video-critic/scripts/check_report.py) to validate the saved report’s scores and timestamps.

## Credits

- The seven Idea Legos framework is Kallaway's. [`sources.md`](runbooks/video-critic/skills/video-critic/references/sources.md) links his original videos and says which parts the skill adds.
- The short-form script principles are paraphrased from [vyralcontent/content-skills](https://github.com/vyralcontent/content-skills) (MIT). The classic line-editing principles come from the works named in [`principles.md`](runbooks/script-edit-feedback/skills/script-edit-feedback/references/principles.md).
- [rea-video](https://github.com/JuneYaooo/rea-video) is by its authors, under Apache-2.0.
