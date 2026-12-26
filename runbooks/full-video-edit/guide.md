# Full video edit

## Trigger on the ask, not the format

Read this guide every time the captain submits a brief for editing a whole video or asks for an end-to-end edit. `REA VIDEO — FINAL SCRIPT + EDITING DIRECTIONS` is one example, not a required title. An incomplete whole-video brief still triggers preparation. Do not start this workflow for script feedback, reference analysis, take grading alone, or an isolated edit unless the captain also asks for a full edit. Keep the existing editor, project, and approved creative direction.

## 1. Prepare first; wait for explicit confirmation

- Run `editing-preflight` first. During preflight, run `take-selection` when there are alternative recorded takes to choose from. If there are no applicable takes, say why; if needed footage or a required skill is unavailable, flag it instead of substituting or guessing. Use the existing skills from the preparation runbook by name, not a rewritten checklist or scoring rubric. Reuse verified preparation for the same brief, script and media rather than rerunning it; refresh what changed and do not start a duplicate task while preparation is active.
- For this delegated workflow, the one-shot editing skill named on the preflight checklist is `full-video-edit`. Read it to check the execution prerequisites without running the edit. If the captain names a separate editing skill, inspect and honor it too; report any missing prerequisites or conflicts before seeking approval.
- Present the preflight checklist with take choices or gaps and get the captain’s explicit confirmation that this version of the brief is ready, as the standing preflight-confirmation rule requires. Until then, keep work to permitted read-only inspection and analysis: do not start production tasks, cut footage, make production assets, change the project, or render. The brief itself, an approved script, and approval to analyze takes are not approval to edit. Resolve essential blockers and reopen preflight if a material input or requirement changes.

## 2. Release only the approved work

Keep the readiness record, approvals and timing map in the shared brief. Give each owner the approved version, permitted frame range and next stop. Reuse unchanged evidence; a new script, source, grade or look invalidates the approvals it affects.

1. **Styleboard:** After explicit preflight confirmation, use the reference to show typography, placement, palette and pacing within the locked look. Stop for approval before editing or motion code. Keep solid-white, single-word Alice captions, the fixed Kallaway insets on solid black, one approved grade for all takes and at most 20% faster speech with pitch preserved.
2. **Hook:** After styleboard approval and the required grade pick, assign only the opening three seconds (or the whole clip if shorter). Render only that hook and stop for review. Do not queue a full render behind the hook.
3. **Rest of edit:** After hook approval, reuse the approved hook work and expand the editable timeline. Hold the full export until the captain explicitly asks for it. Approval of one step never authorizes the next export.

## 3. Delegate only the work that can run independently

Within the current stage, tag each task brief with `full-video-edit` and give it the shared edit brief and its own acceptance check. Record the confirmed script and take selections, settings and style, stable section/line IDs with source in/out points, deliverables, allowed resources, and where each task may write and hand off work. Use the project’s existing timeline timebase. All tasks read the same inputs, but each owns a separate output path or track handoff. Do not have multiple tasks edit the same live timeline.

Grade every A-roll with the `color-grading` skill. One owner makes its three preview grades from the confirmed takes and gets the captain's pick. Only then does that owner apply the grade to the A-roll, and assembly uses the graded A-roll.

- Start the smallest useful set of independent tasks together: group related B-roll and animation by script section or style, assign captions and sound effects to their own tracks when needed, and give shared asset gathering to one owner. Combine small related pieces rather than opening a task per clip. Do not split out work the brief does not need.
- Start asset gathering alongside work that already has inputs. Only a piece needing a missing asset waits on that asset. Start caption text, effects cues and similar work against the stable line IDs; where exact timing is necessary, give those tasks a shared timing map as soon as it exists. Prepare the map once, for only the downstream work that needs it. Keep final conform in assembly so a moving cut does not force every contributor to redo their work.
- Use the app’s task dependencies so each dependent task waits on its actual inputs. Use a program only when it is available and appropriate under the `programs` skill and the work can stay isolated; otherwise route named tasks with the same dependencies. A task that cannot safely run in parallel must wait, not write into another task’s area. Before launch, check that every output can reach the assembly owner through an authorized artifact handoff or an agreed project path they can read.
- Cap combined heavy jobs for the edit on the editing machine at **two at once**, never three, including any take-analysis work and heavy jobs started by other contributors to this edit. Treat two as a ceiling, not a guarantee: run one at a time if memory needs are unknown, headroom is tight, or memory pressure appears. Count the whole workload, including encoder subprocesses. Give a heavy stage a slot before it starts and release that slot when its run ends. If the coordinator cannot grant slots live, route heavy stages in bounded batches with dependencies. Require `infinitary-load-axi run` CPU and memory reservations as well; use measured peaks to refine later declarations. While heavy work queues, keep safe lightweight work moving.

## 4. Assemble, review, and deliver in that order

1. **Assemble:** One assembly owner waits until every required piece is verified and accessible. That owner brings the pieces into the existing editor, conforms to the cut, resolves transitions and audio balance, and exports only the approved range when its render gate permits. A missing required component blocks assembly; it is not an empty placeholder or an unapproved substitution.
2. **Review:** A separate final reviewer waits for assembly and checks the actual export against the confirmed script, direction, and delivery specs. Send fixes only to the affected owner, then reassemble and recheck the revised export before delivery.
3. **Deliver:** Put the reviewed final files in `~/Downloads` with unused names; never overwrite. Retain a project copy where needed. Verify the delivered copies and report the exact paths and any approved omissions. Delivery here is local, not publication or upload.
