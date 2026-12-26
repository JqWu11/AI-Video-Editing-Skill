import type { PanelTaskRow, StoreValue } from "@infinitary/contracts";

export const LIMIT = 5;
export const TEXT_LIMIT = 120;
export const SIGNAL_KEY = "today";
export type SignalItem = { kind: "task"; id: string } | { kind: "note"; id: string; text: string };
/** Names one priority without its words: the thing a move picks up and the one it lands beside. */
export type SignalRef = { kind: "task" | "note"; id: string };
export type Signal = { day: string; items: SignalItem[] };
export type SignalTask = Pick<PanelTaskRow, "id" | "status" | "projectId" | "title" | "key">;

const date = new Intl.DateTimeFormat("en-CA", {
  timeZone: "America/Detroit", year: "numeric", month: "2-digit", day: "2-digit",
});

export function signalDay(at = Date.now()): string {
  const parts = Object.fromEntries(date.formatToParts(at).map(({ type, value }) => [type, value]));
  return `${parts.year}-${parts.month}-${parts.day}`;
}

// Find the boundary by calendar date rather than assuming every day is 24 hours.
export function nextSignalDay(at: number): number {
  const day = signalDay(at);
  let start = at;
  let end = at + 26 * 60 * 60 * 1000;
  while (end - start > 1) {
    const middle = Math.floor((start + end) / 2);
    if (signalDay(middle) === day) start = middle;
    else end = middle;
  }
  return end;
}

function isId(value: unknown): value is string {
  return typeof value === "string" && value.length > 0 && value.length <= 128;
}

export function selectedIds(value: unknown): string[] {
  return Array.isArray(value) ? [...new Set(value.filter(isId))].slice(0, LIMIT) : [];
}

// A typed priority is one line of plain words, kept short enough for a rail row.
export function noteText(value: unknown): string {
  return typeof value === "string" ? value.replace(/\s+/g, " ").trim().slice(0, TEXT_LIMIT) : "";
}

export function newNoteId(at = Date.now()): string {
  return `note-${at.toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

function readItem(value: unknown): SignalItem | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const item = value as Record<string, unknown>;
  if (item.kind === "task" && isId(item.id)) return { kind: "task", id: item.id };
  if (item.kind === "note" && isId(item.id)) {
    const text = noteText(item.text);
    return text ? { kind: "note", id: item.id, text } : null;
  }
  return null;
}

function sameItem(a: SignalRef, b: SignalRef): boolean {
  return a.kind === b.kind && a.id === b.id;
}

export function readRef(value: unknown): SignalRef | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const ref = value as Record<string, unknown>;
  return (ref.kind === "task" || ref.kind === "note") && isId(ref.id) ? { kind: ref.kind, id: ref.id } : null;
}

export function refKey(ref: SignalRef): string {
  return `${ref.kind}:${ref.id}`;
}

// Takes one priority out and puts it just before or just after another, keeping every other in its place.
export function moveItems<T extends SignalRef>(items: T[], move: SignalRef, to: SignalRef, after: boolean): T[] | null {
  const from = items.findIndex((item) => sameItem(item, move));
  if (from < 0 || !items.some((item) => sameItem(item, to))) return null;
  if (sameItem(move, to)) return items;
  const rest = items.filter((_, at) => at !== from);
  const target = rest.findIndex((item) => sameItem(item, to));
  rest.splice(after ? target + 1 : target, 0, items[from]);
  return rest;
}

export function readSignal(value: StoreValue | undefined): Signal | null {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  if (typeof value.day !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value.day)) return null;
  // Picks saved before typed priorities existed hold only task ids.
  const read = Array.isArray(value.items)
    ? value.items.flatMap((entry) => { const item = readItem(entry); return item ? [item] : []; })
    : selectedIds(value.ids).map((id): SignalItem => ({ kind: "task", id }));
  const items = read.filter((item, index) => read.findIndex((other) => sameItem(item, other)) === index);
  return { day: value.day, items: items.slice(0, LIMIT) };
}

export function todayItems(signal: Signal | null, day: string): SignalItem[] {
  return signal?.day === day ? signal.items : [];
}

export function liveTasks<T extends SignalTask>(tasks: T[]): T[] {
  return tasks.filter((task) => task.status === "open" || task.status === "active");
}

export type SignalEntry<T> = { kind: "task"; task: T } | { kind: "note"; id: string; text: string };

export function entryRef<T extends SignalTask>(entry: SignalEntry<T>): SignalRef {
  return entry.kind === "task" ? { kind: "task", id: entry.task.id } : { kind: "note", id: entry.id };
}

// Today's priorities in the captain's order: typed ones always, picked tasks while open or active.
export function todayEntries<T extends SignalTask>(tasks: T[], signal: Signal | null, day: string): SignalEntry<T>[] {
  const live = new Map(tasks.map((task) => [task.id, task]));
  return todayItems(signal, day).flatMap((item): SignalEntry<T>[] => {
    if (item.kind === "note") return [item];
    const task = live.get(item.id);
    return task ? [{ kind: "task", task }] : [];
  });
}

export function pickedTasks<T extends SignalTask>(tasks: T[], signal: Signal | null, day: string): T[] {
  return todayEntries(tasks, signal, day).flatMap((entry) => entry.kind === "task" ? [entry.task] : []);
}

export function projectEntries<T extends SignalTask>(entries: SignalEntry<T>[], projectId: string | null): SignalEntry<T>[] {
  return projectId === null ? entries
    : entries.filter((entry) => entry.kind === "note" || entry.task.projectId === projectId);
}

export function projectTasks<T extends SignalTask>(tasks: T[], projectId: string | null): T[] {
  return projectId === null ? tasks : tasks.filter((task) => task.projectId === projectId);
}

export function searchTasks<T extends SignalTask>(tasks: T[], query: string): T[] {
  const term = query.trim().toLowerCase();
  return tasks.filter((task) => task.title.toLowerCase().includes(term) || task.key.toLowerCase().includes(term));
}

export type SignalEdit =
  | { day: string; remove: string[] }
  | { day: string; remove: string[]; id: string; pick: boolean }
  | { day: string; remove: string[]; note: string; text: string }
  | { day: string; remove: string[]; move: SignalRef; to: SignalRef; after: boolean };
// "missing": the priority being moved, or the one it was dropped beside, is no longer on today's list.
export type EditResult = "saved" | "full" | "day-changed" | "missing";

export function editSignal(current: Signal | null, edit: SignalEdit, day: string): {
  next: Signal | null; result: EditResult;
} {
  const prune = !("id" in edit) && !("note" in edit) && !("move" in edit);
  if (!prune && edit.day !== day) return { next: current, result: "day-changed" };
  if (prune && current?.day !== edit.day) return { next: current, result: "saved" };
  let items = todayItems(current, day).filter((item) => item.kind !== "task" || !edit.remove.includes(item.id));
  if ("id" in edit) {
    const task: SignalItem = { kind: "task", id: edit.id };
    if (!edit.pick) items = items.filter((item) => !sameItem(item, task));
    else if (!items.some((item) => sameItem(item, task))) {
      if (items.length >= LIMIT) return { next: current, result: "full" };
      items = [...items, task];
    }
  } else if ("note" in edit) {
    const text = noteText(edit.text);
    const note: SignalItem = { kind: "note", id: edit.note, text };
    const index = items.findIndex((item) => sameItem(item, note));
    if (!text) items = items.filter((item) => !sameItem(item, note));
    else if (index >= 0) items = items.map((item, at) => at === index ? note : item);
    else {
      if (items.length >= LIMIT) return { next: current, result: "full" };
      items = [...items, note];
    }
  } else if ("move" in edit) {
    const moved = moveItems(items, edit.move, edit.to, edit.after);
    if (!moved) return { next: current, result: "missing" };
    items = moved;
  }
  return { next: items.length ? { day, items } : null, result: "saved" };
}

export function sameSignal(a: Signal | null, b: Signal | null): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}
