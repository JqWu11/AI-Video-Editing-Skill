import type { PanelProps, PanelTaskBoard } from "@infinitary/contracts";
import { useEffect, useMemo, useState } from "react";
import { liveTasks, nextSignalDay, readSignal, SIGNAL_KEY, signalDay, todayEntries, todayItems } from "./signal";
import type { Signal } from "./signal";

function useDay() {
  const [, setDay] = useState(signalDay);
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const refresh = () => {
      clearTimeout(timer);
      const now = Date.now();
      setDay(signalDay(now));
      timer = setTimeout(refresh, nextSignalDay(now) - now);
    };
    refresh();
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, []);
  // A render triggered by a board or store change can also follow a window suspension.
  return signalDay();
}

export function useSignal({ reads, store }: Pick<PanelProps, "reads" | "store">) {
  const [board, setBoard] = useState<PanelTaskBoard | null>(null);
  const [value, setValue] = useState<{ signal: Signal | null; failed: boolean } | null>(null);
  const day = useDay();
  useEffect(() => reads.subscribe("tasks.board", { closed: false }, (next) => {
    setBoard((previous) => !previous || next.seq >= previous.seq ? next : previous);
  }), [reads]);
  useEffect(() => {
    let active = true;
    let request = 0;
    const refresh = () => {
      const token = ++request;
      void store.get(SIGNAL_KEY).then((stored) => {
        if (active && token === request) setValue({ signal: readSignal(stored), failed: false });
      }, () => {
        if (active && token === request) setValue({ signal: null, failed: true });
      });
    };
    const unsubscribe = store.subscribe((key) => { if (key === SIGNAL_KEY) refresh(); });
    refresh();
    return () => { active = false; unsubscribe(); };
  }, [store]);
  const signal = value?.signal ?? null;
  const live = useMemo(() => liveTasks(board?.tasks ?? []), [board]);
  const entries = useMemo(() => todayEntries(live, signal, day), [live, signal, day]);
  const picked = useMemo(() => entries.flatMap((entry) => entry.kind === "task" ? [entry.task] : []), [entries]);
  // Picks whose tasks finished or were dropped free their slots once the board has been read.
  const remove = useMemo(() => board
    ? todayItems(signal, day).flatMap((item) => item.kind === "task" && !picked.some((task) => task.id === item.id) ? [item.id] : [])
    : [], [signal, board, day, picked]);
  const total = todayItems(signal, day).length - remove.length;
  const stored = !!value && !value.failed;
  return { day, signal, live, entries, picked, remove, total, stored, ready: !!board && stored, failed: value?.failed };
}
