#!/bin/bash
# run_offline.sh INPUT NEW_OUTPUT_DIR: the pinned rea-video deterministic report, network denied by sandbox-exec.
# Reads REA_PYTHON (the runtime's Python) and REA_RUNTIME (the folder holding source/ and site/), both required.
# Inside the sandbox: no network; no reads under /Users or /Volumes except the input, the runtime, the scratch
# folder and the output; writes only to the scratch folder, the output and /dev. Scratch is removed afterwards.
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: run_offline.sh INPUT NEW_OUTPUT_DIR" >&2; exit 2; }
: "${REA_PYTHON:?set REA_PYTHON to the runtime Python}" "${REA_RUNTIME:?set REA_RUNTIME to the folder with source/ and site/}"
abs() { python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$1"; }
in=$(abs "$1"); out=$(abs "$2"); rt=$(abs "$REA_RUNTIME")
[ -f "$in" ] || { echo "no input file: $in" >&2; exit 2; }
[ ! -e "$out" ] || { echo "$out exists; pick a new output directory" >&2; exit 2; }
[ -d "$rt/source/rea_video" ] && [ -d "$rt/site" ] || { echo "$rt lacks source/rea_video or site" >&2; exit 2; }
for p in "$in" "$out" "$rt"; do case "$p" in *'"'*|*'\'*) echo "unsupported character in $p" >&2; exit 2;; esac; done
scratch=$(abs "$(mktemp -d "${TMPDIR:-/tmp}/rea-offline.XXXXXX")")
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch"/{home,tmp,rv-home,models,cache} "$out"
profile="(version 1)(allow default)(deny network*)
(deny file-read* (subpath \"/Users\") (subpath \"/Volumes\"))
(allow file-read* (literal \"$in\") (subpath \"$rt\") (subpath \"$scratch\") (subpath \"$out\") (literal \"/Users\"))
(deny file-write*)
(allow file-write* (subpath \"$scratch\") (subpath \"$out\") (subpath \"/dev\"))"
code='import runpy,sys; sys.path[:0]=sys.argv[1:3]; sys.argv=["rea-video",*sys.argv[3:]]; runpy.run_module("rea_video",run_name="__main__",alter_sys=True)'
env -i PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin" LC_ALL=C HOME="$scratch/home" TMPDIR="$scratch/tmp/" \
  REA_VIDEO_HOME="$scratch/rv-home" REA_VIDEO_MODELS="$scratch/models" XDG_CACHE_HOME="$scratch/cache" \
  sandbox-exec -p "$profile" "$REA_PYTHON" -I -S -B -c "$code" "$rt/source" "$rt/site" \
  decompose "$in" -o "$out" --no-vlm --no-whole --no-stems --no-ocr --no-asr --no-speakers --no-moments --lang en
for f in VIDEO.md report.html; do [ -s "$out/$f" ] || { echo "missing or empty $out/$f" >&2; exit 1; }; done
echo "ok $out"
