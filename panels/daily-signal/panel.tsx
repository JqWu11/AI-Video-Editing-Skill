import type { PanelProps, PanelTaskRow } from "@infinitary/contracts";
import { focusWithRing, Empty, IconButton, Row, TaskStatusMark, taskStatusOf } from "@infinitary/ui";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { KeyboardEvent, PointerEvent as ReactPointerEvent, RefObject } from "react";
import {
  entryRef, LIMIT, moveItems, newNoteId, noteText, projectEntries, refKey, signalDay, TEXT_LIMIT, todayEntries, todayItems,
} from "./signal";
import type { EditResult, Signal, SignalItem, SignalRef } from "./signal";
import { useSignal } from "./use-signal";
import css from "./panel.css";

function sends(event: KeyboardEvent<HTMLInputElement>): boolean {
  return event.key === "Enter" && !event.nativeEvent.isComposing && !event.repeat;
}

function RemoveIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M18 6 6 18" /><path d="m6 6 12 12" />
    </svg>
  );
}

function GripIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="9" cy="12" r="1" /><circle cx="9" cy="5" r="1" /><circle cx="9" cy="19" r="1" />
      <circle cx="15" cy="12" r="1" /><circle cx="15" cy="5" r="1" /><circle cx="15" cy="19" r="1" />
    </svg>
  );
}

const MOVE_KEYS = "Alt+ArrowUp Alt+ArrowDown";
// A press on a grip that travels less than this stays a press, as a panel header's does.
const PICK_UP = 5;

// One typed priority, always a field: Enter or leaving it saves, Esc puts back what was saved,
// and an empty field or the remove button clears the priority.
type Save = (id: string, text: string, refocus?: boolean) => Promise<boolean>;

function NoteField({ id, text, place, save, movable }: {
  id: string; text: string; place: number; save: Save; movable: boolean;
}) {
  const [draft, setDraft] = useState(text);
  const editing = useRef(false);
  const sent = useRef(text);
  useEffect(() => {
    sent.current = text;
    if (!editing.current) setDraft(text);
  }, [text]);

  function commit(value: string, refocus = false) {
    const next = noteText(value);
    if (next === sent.current) return;
    sent.current = next;
    void save(id, next, refocus).then((ok) => { if (!ok) sent.current = text; });
  }

  return (
    <div className="daily-signal-item">
      <span className="daily-signal-mark" aria-hidden="true" />
      <input className="daily-signal-field" type="text" value={draft} maxLength={TEXT_LIMIT}
        aria-label={`Priority ${place}`} aria-keyshortcuts={movable ? MOVE_KEYS : undefined} spellCheck
        onFocus={() => { editing.current = true; }}
        onChange={(event) => setDraft(event.currentTarget.value)}
        onKeyDown={(event) => {
          if (sends(event)) { event.preventDefault(); commit(draft, true); }
          else if (event.key === "Escape") {
            event.preventDefault();
            setDraft(sent.current);
          }
        }}
        onBlur={() => { editing.current = false; commit(draft); }} />
      <span className="daily-signal-remove">
        <IconButton label="Remove this priority" tone="quiet" size={28} onClick={() => commit("", true)}>
          <RemoveIcon />
        </IconButton>
      </span>
    </div>
  );
}

function AddField({ save, field }: { save: Save; field: RefObject<HTMLInputElement | null> }) {
  const [draft, setDraft] = useState("");
  const busy = useRef(false);

  async function add() {
    const text = noteText(draft);
    if (!text || busy.current) return;
    busy.current = true;
    try {
      if (await save(newNoteId(), text)) setDraft((now) => noteText(now) === text ? "" : now);
    } finally {
      busy.current = false;
    }
  }

  return (
    <div className="daily-signal-item daily-signal-item-add">
      <input ref={field} className="daily-signal-field daily-signal-add" type="text" value={draft}
        maxLength={TEXT_LIMIT} placeholder="Add a priority" aria-label="Add a priority for today" spellCheck
        onChange={(event) => setDraft(event.currentTarget.value)}
        onKeyDown={(event) => {
          if (sends(event)) { event.preventDefault(); void add(); }
          else if (event.key === "Escape" && draft) { event.preventDefault(); setDraft(""); }
        }}
        onBlur={() => { void add(); }} />
    </div>
  );
}

function TaskRow({ task, point, view }: Pick<PanelProps, "point" | "view"> & { task: PanelTaskRow }) {
  return (
    <Row title={task.title} trailing={task.key}
      mark={<TaskStatusMark status={taskStatusOf(task)} />}
      selected={view.shownTaskId === task.id || view.openTaskIds.includes(task.id)}
      onClick={() => { void point.openTask(task.id); }} />
  );
}

type Order = { base: Signal | null; day: string; items: SignalItem[] };
type Press = { key: string; pointerId: number; y: number; moving: boolean; gap: number | null };
type Follow = { key: string; start: number | null; end: number | null };

export default function DailySignal({ reads, store, rail, asks, point, view, invoke }: PanelProps) {
  const { day, signal, live, entries, remove, total, stored, failed } = useSignal({ reads, store });
  // A move shows at once and holds until the store's next read of today's list replaces it.
  const [order, setOrder] = useState<Order | null>(null);
  const pendingItems = order && order.base === signal && order.day === day ? order.items : null;
  const ordered = pendingItems ? todayEntries(live, { day, items: pendingItems }, day) : entries;
  const shown = projectEntries(ordered, view.focusedProjectId);
  const count = shown.length;
  const movable = count > 1;
  const [notice, setNotice] = useState("");
  const [moved, setMoved] = useState("");
  const body = useRef<HTMLDivElement>(null);
  const addField = useRef<HTMLInputElement>(null);
  const [focusAdd, setFocusAdd] = useState(false);
  const [drag, setDrag] = useState<{ key: string; gap: number | null } | null>(null);
  const press = useRef<Press | null>(null);
  const follow = useRef<Follow | null>(null);

  useEffect(() => {
    rail?.summarize(count ? [{ text: `${count} left` }] : null);
  }, [rail, count]);
  useEffect(() => asks.onFocus(() => {
    const first = body.current?.querySelector<HTMLElement>("input, button");
    if (first) focusWithRing(first);
  }), [asks]);
  useEffect(() => {
    if (!signal || (signal.day === day && !remove.length)) return;
    void invoke("update", { day: signal.day, remove }).catch(() => {});
  }, [day, signal, remove, invoke]);
  // After a priority is cleared from the keyboard or its button, typing carries on in the add field.
  useEffect(() => {
    if (!focusAdd || !addField.current) return;
    setFocusAdd(false);
    addField.current.focus();
  }, [focusAdd, total]);
  // Escape while a priority is held puts it back where it was.
  const dragging = !!drag;
  useEffect(() => {
    if (!dragging) return;
    const cancel = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      press.current = null;
      setDrag(null);
    };
    window.addEventListener("keydown", cancel, true);
    return () => window.removeEventListener("keydown", cancel, true);
  }, [dragging]);
  // A priority moved from the keyboard keeps focus, even when the list's redraw lets it go.
  useEffect(() => {
    const letGo = () => { follow.current = null; };
    document.addEventListener("pointerdown", letGo, true);
    return () => document.removeEventListener("pointerdown", letGo, true);
  }, []);
  useLayoutEffect(() => {
    const want = follow.current;
    const root = body.current;
    if (!want || !root) return;
    const row = [...root.querySelectorAll<HTMLElement>("[data-signal-row]")].find((el) => el.dataset.signalRow === want.key);
    const active = document.activeElement;
    if (active && active !== document.body && active !== document.documentElement) {
      if (!row?.contains(active)) follow.current = null;
      return;
    }
    const target = row?.querySelector<HTMLElement>("input, button, [tabindex]");
    if (!target) return;
    if (target instanceof HTMLInputElement) {
      target.focus();
      if (want.start !== null) target.setSelectionRange(want.start, want.end ?? want.start);
    } else {
      focusWithRing(target);
    }
  });

  function ready(): boolean {
    if (!stored) {
      setNotice(failed ? "Could not read your priorities. Try again." : "Still reading your priorities. Try again.");
      return false;
    }
    if (signalDay() !== day) {
      setNotice("The day changed. Add your priorities for today.");
      return false;
    }
    return true;
  }

  async function save(id: string, text: string, refocus = false): Promise<boolean> {
    if (!ready()) return false;
    try {
      const result = await invoke<EditResult>("update", { day, remove, note: id, text });
      if (result === "full") setNotice(`You have ${LIMIT} priorities. Clear one to add another.`);
      if (result === "day-changed") setNotice("The day changed. Add your priorities for today.");
      if (result !== "saved") return false;
      setNotice("");
      if (!text && refocus) setFocusAdd(true);
      return true;
    } catch {
      setNotice("Could not save your priorities. Try again.");
      return false;
    }
  }

  async function move(ref: SignalRef, to: SignalRef, after: boolean, keep: Follow | null) {
    if (!ready()) return;
    const base = pendingItems ?? todayItems(signal, day);
    const items = moveItems(base, ref, to, after);
    if (!items || items.every((item, at) => item === base[at])) return;
    const next = projectEntries(todayEntries(live, { day, items }, day), view.focusedProjectId);
    const place = next.findIndex((entry) => refKey(entryRef(entry)) === refKey(ref)) + 1;
    follow.current = keep;
    setOrder({ base: signal, day, items });
    setNotice("");
    setMoved(`Moved to place ${place} of ${next.length}.`);
    try {
      const result = await invoke<EditResult>("update", { day, remove, move: ref, to, after });
      if (result === "saved") return;
      setOrder(null);
      setNotice(result === "day-changed" ? "The day changed. Add your priorities for today."
        : "That priority changed in another window. Try the move again.");
    } catch {
      setOrder(null);
      setNotice("Could not save the new order. Try again.");
    }
  }

  // Option-Up and Option-Down move the focused priority one place among those shown.
  function moveByKey(event: KeyboardEvent<HTMLDivElement>, index: number) {
    if (!event.altKey || event.metaKey || event.ctrlKey || event.shiftKey || event.nativeEvent.isComposing) return;
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    event.preventDefault();
    const up = event.key === "ArrowUp";
    const other = shown[up ? index - 1 : index + 1];
    if (!other) return;
    const field = event.target instanceof HTMLInputElement ? event.target : null;
    const ref = entryRef(shown[index]);
    void move(ref, entryRef(other), !up, { key: refKey(ref), start: field?.selectionStart ?? null, end: field?.selectionEnd ?? null });
  }

  // The gap the pointer is over, counted in rows above it; none where the held row would stay put.
  function gapAt(y: number, key: string): number | null {
    const rows = [...(body.current?.querySelectorAll<HTMLElement>("[data-signal-row]") ?? [])];
    const gap = rows.filter((row) => { const box = row.getBoundingClientRect(); return box.top + box.height / 2 < y; }).length;
    const from = rows.findIndex((row) => row.dataset.signalRow === key);
    return from < 0 || gap === from || gap === from + 1 ? null : gap;
  }

  function grip(key: string) {
    return {
      onPointerDown(event: ReactPointerEvent<HTMLSpanElement>) {
        if (event.button !== 0 || press.current) return;
        event.preventDefault();
        press.current = { key, pointerId: event.pointerId, y: event.clientY, moving: false, gap: null };
        event.currentTarget.setPointerCapture(event.pointerId);
      },
      onPointerMove(event: ReactPointerEvent<HTMLSpanElement>) {
        const pressed = press.current;
        if (!pressed || pressed.pointerId !== event.pointerId) return;
        if (!pressed.moving && Math.abs(event.clientY - pressed.y) < PICK_UP) return;
        pressed.moving = true;
        pressed.gap = gapAt(event.clientY, key);
        setDrag({ key, gap: pressed.gap });
      },
      onPointerUp(event: ReactPointerEvent<HTMLSpanElement>) {
        const pressed = press.current;
        if (!pressed || pressed.pointerId !== event.pointerId) return;
        press.current = null;
        setDrag(null);
        if (!pressed.moving || pressed.gap === null) return;
        const from = shown.find((entry) => refKey(entryRef(entry)) === key);
        const beside = pressed.gap < shown.length ? shown[pressed.gap] : shown[shown.length - 1];
        if (from && beside) void move(entryRef(from), entryRef(beside), pressed.gap >= shown.length, null);
      },
      onPointerCancel() {
        press.current = null;
        setDrag(null);
      },
      onLostPointerCapture(event: ReactPointerEvent<HTMLSpanElement>) {
        if (press.current?.pointerId !== event.pointerId) return;
        press.current = null;
        setDrag(null);
      },
    };
  }

  function landing(index: number): "before" | "after" | undefined {
    if (!drag || drag.gap === null) return undefined;
    if (drag.gap === index) return "before";
    return drag.gap === shown.length && index === shown.length - 1 ? "after" : undefined;
  }

  return (
    <div className="daily-signal" ref={body} data-dragging={dragging || undefined}>
      <style>{css}</style>
      {shown.map((entry, index) => {
        const key = refKey(entryRef(entry));
        return (
          <div key={key} className="daily-signal-row" data-signal-row={key} data-movable={movable || undefined}
            data-held={drag?.key === key || undefined} data-landing={landing(index)}
            onKeyDown={movable ? (event) => moveByKey(event, index) : undefined}>
            {entry.kind === "task"
              ? <TaskRow task={entry.task} point={point} view={view} />
              : <NoteField id={entry.id} text={entry.text} place={index + 1} save={save} movable={movable} />}
            {movable && (
              <span className="daily-signal-grip" aria-hidden="true" title="Drag to move, or ⌥↑ ⌥↓" {...grip(key)}>
                <GripIcon />
              </span>
            )}
          </div>
        );
      })}
      {failed ? <Empty>Could not read your priorities.</Empty>
        : total < LIMIT ? <AddField save={save} field={addField} />
        : <Empty>{`${LIMIT} of ${LIMIT} set. Clear one to add another.`}</Empty>}
      {notice && <Empty>{notice}</Empty>}
      <span className="daily-signal-said" role="status">{moved}</span>
    </div>
  );
}
