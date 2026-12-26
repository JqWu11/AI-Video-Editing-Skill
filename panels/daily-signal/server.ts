import type { ServerAction } from "@infinitary/contracts";
import { editSignal, readRef, readSignal, sameSignal, selectedIds, SIGNAL_KEY, signalDay } from "./signal";
import type { EditResult, SignalEdit } from "./signal";

function readEdit(input: unknown): SignalEdit {
  if (!input || typeof input !== "object" || !("day" in input) || typeof input.day !== "string") {
    throw new Error("Expected a Daily Signal date");
  }
  const base = { day: input.day, remove: selectedIds("remove" in input ? input.remove : undefined) };
  if ("id" in input && typeof input.id === "string" && "pick" in input && typeof input.pick === "boolean") {
    return { ...base, id: input.id, pick: input.pick };
  }
  if ("note" in input && typeof input.note === "string" && input.note.length > 0 && input.note.length <= 128
    && "text" in input && typeof input.text === "string") {
    return { ...base, note: input.note, text: input.text };
  }
  if ("move" in input && "to" in input && "after" in input && typeof input.after === "boolean") {
    const move = readRef(input.move);
    const to = readRef(input.to);
    if (move && to) return { ...base, move, to, after: input.after };
  }
  return base;
}

// Serialize chooser picks, typed priorities, moves and board-driven pruning, including across windows.
let pending: Promise<unknown> = Promise.resolve();
const update: ServerAction = (input, { db }) => {
  const edit = readEdit(input);
  const run = pending.then(async (): Promise<EditResult> => {
    const current = readSignal(await db.get(SIGNAL_KEY));
    const { next, result } = editSignal(current, edit, signalDay());
    if (next && !sameSignal(next, current)) await db.set(SIGNAL_KEY, next);
    else if (!next && current) await db.delete(SIGNAL_KEY);
    return result;
  });
  pending = run.catch(() => {});
  return run;
};

export const actions = { update };
