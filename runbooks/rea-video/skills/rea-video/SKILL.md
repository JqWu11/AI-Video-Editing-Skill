---
name: rea-video-analysis
description: Analyze a user-provided video with the pinned local rea-video workflow and explain its deterministic report limits.
---

# Rea-video analysis

Use this skill when someone asks for a local breakdown of a video. The reviewed source is [rea-video](https://github.com/JuneYaooo/rea-video) (Apache-2.0), pinned at commit `80deb2b46c09242aa3bf20fcd2ba65beb84c0345`. Its isolated Python runtime lives in a `.rea-video-runtime/` folder with `source/` (the pinned checkout) and `site/` (its Python dependencies, installed into that folder). That runtime is not part of this repository; set it up yourself from the upstream project.

## Run a deterministic report

Run steps 2 to 5 with this skill's kept script instead of building the sandbox by hand:

```sh
REA_PYTHON="<python3>" REA_RUNTIME="<runtime>" scripts/run_offline.sh "<input>" "<new-output-directory>"
```

It runs the command in step 2 under `sandbox-exec` with network denied, no reads under `/Users` or `/Volumes` except the input, the runtime, its scratch folder and the output, and writes only to scratch, the output and `/dev`. It sets the step 4 variables to a fresh scratch folder it deletes afterwards, refuses an output directory that exists, and fails unless `VIDEO.md` and `report.html` are nonempty. Its report matches a run with unrestricted reads apart from the recorded run time. Run `scripts/test_run_offline.py` after changing it. Use the steps below by hand only where the script cannot run.

1. Use the user's exact input file. Do not copy, upload, or overwrite it. Choose a new, dedicated output directory that does not already exist.
2. Invoke the pinned source and isolated dependencies with the runtime's Python. Replace `<python3>` with the Python that built the runtime, `<runtime>` with the absolute path of `.rea-video-runtime/`, and `<input>` and `<new-output-directory>` with the supplied absolute paths:

   ```sh
   "<python3>" -I -S -B -c 'import runpy,sys; sys.path[:0]=sys.argv[1:3]; sys.argv=["rea-video",*sys.argv[3:]]; runpy.run_module("rea_video",run_name="__main__",alter_sys=True)' "<runtime>/source" "<runtime>/site" decompose "<input>" -o "<new-output-directory>" --no-vlm --no-whole --no-stems --no-ocr --no-asr --no-speakers --no-moments --lang en
   ```

3. Run through an OS-enforced network-denied sandbox. The `--no-*` flags alone are not network containment: the pinned pipeline can attempt to fetch a YuNet face model. Use an empty, writable `REA_VIDEO_MODELS` cache and keep network denied so its local bundled Haar fallback can be used. Never weaken the sandbox to make a run succeed.
4. Keep each run's `HOME`, `TMPDIR`, `REA_VIDEO_HOME`, `REA_VIDEO_MODELS` and `XDG_CACHE_HOME` in dedicated scratch directories. Restrict readable files to the selected input, pinned source, runtime and required OS/media libraries; restrict writes to scratch and the new output directory. Do not set `--env-file`, `--vlm` or `--meta`, and do not invoke model or cloud commands.
5. Check that `VIDEO.md` and `report.html` exist and are nonempty and that generated assets stay in the new output directory. Report failures instead of broadening permissions.

## Explain what the report can and cannot say

The offline deterministic route provides local media measurements and candidate shot, pacing and audio observations. It does not provide automatic transcription, OCR, speaker attribution, stem separation, VLM interpretation or reliable semantic claims about how a shot was made. Describe uncertain measurements as candidates, not confirmed identities or provenance. A human visual review is needed for composition, text, transitions and semantic interpretation. Treat generated HTML as untrusted and preview it only with network denied.
