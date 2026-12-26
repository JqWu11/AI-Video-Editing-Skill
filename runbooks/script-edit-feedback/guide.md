# Route script edit feedback

When the captain asks for edit feedback on a script, route the work to a new crewmate task in the personal workspace using the `script-edit-feedback` skill. Two entry points:

- From the Script feedback panel: the message says "Edit feedback on script <id> from the Script feedback panel". The panel has already saved `records/script-feedback/<id>/script.md` and `request.json`. Carry the id into the task; do not paste the script.
- With a script in a message: make a new id of the form `sf-YYYYMMDD-N` (the date in the captain's time zone, N the next unused number under `records/script-feedback/`), and tell the crewmate to write `script.md` and `request.json` (`id`, `title`, `depth` as `line`, `createdAt`) there first. Carry the script text and any depth the captain named (Restructure means `restructure`).

One script is one task. Do not route a script that is only quoted for another purpose, such as a rewrite from scratch, a translation or a code review. The review is read in the panel's card; the task ends with a one-line note.
