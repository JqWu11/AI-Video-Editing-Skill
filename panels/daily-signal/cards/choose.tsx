import type { PanelProps } from "@infinitary/contracts";
import { Empty, Input, focusWithRing } from "@infinitary/ui";
import { useEffect, useRef, useState } from "react";
import { LIMIT, projectTasks, searchTasks, signalDay } from "../signal";
import type { EditResult } from "../signal";
import { useSignal } from "../use-signal";
import css from "./choose.css";

const RESULT_LIMIT = 24;

export default function Choose({ card, reads, store, view, invoke }: PanelProps) {
  const [query, setQuery] = useState(() => typeof card?.kept === "string" ? card.kept : "");
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState("");
  const inFlight = useRef(false);
  const search = useRef<HTMLDivElement>(null);
  const { day, live, picked, remove, total, ready, failed } = useSignal({ reads, store });
  const scoped = projectTasks(live, view.focusedProjectId);
  const matching = searchTasks(scoped, query);
  const count = total;
  const full = count >= LIMIT;

  useEffect(() => {
    const input = search.current?.querySelector("input");
    if (input) focusWithRing(input);
  }, [card?.revision]);

  async function choose(id: string, pick: boolean) {
    if (inFlight.current || !ready || (pick && full)) return;
    if (day !== signalDay()) {
      setNotice("The day changed. Pick again for today.");
      return;
    }
    inFlight.current = true;
    setPending(true);
    setNotice("");
    try {
      const result = await invoke<EditResult>("update", { day, remove, id, pick });
      if (result === "full") setNotice("Remove one to add another.");
      if (result === "day-changed") setNotice("The day changed. Pick again for today.");
    } catch {
      setNotice("Could not save your picks. Try again.");
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  return (
    <div className="daily-signal-chooser">
      <style>{css}</style>
      <div ref={search}>
        <Input type="search" aria-label="Find a task by title or key" placeholder="Find a task by title or key"
          value={query} onChange={(event: { currentTarget: HTMLInputElement }) => {
            const next = event.currentTarget.value.slice(0, 160);
            setQuery(next);
            if (card) void card.keep(next).catch(() => {});
          }} />
      </div>
      <p className="daily-signal-count" role="status">
        {ready && <><span>{count} of {LIMIT}</span> set for today.{full ? " Remove one to add another." : ""}</>}
      </p>
      {notice && <Empty>{notice}</Empty>}
      {!ready ? <Empty>{failed ? "Could not read your picks." : "No task list yet."}</Empty>
        : !matching.length ? <Empty>{query.trim() ? "No matching tasks." : "No open or active tasks in this view."}</Empty>
        : <div className="daily-signal-results" aria-label="Tasks">
          {matching.slice(0, RESULT_LIMIT).map((task) => {
            const selected = picked.some(({ id }) => id === task.id);
            return (
              <button key={task.id} className="daily-signal-choice" type="button"
                aria-pressed={selected} aria-disabled={pending || (full && !selected)}
                onClick={() => { void choose(task.id, !selected); }}>
                <span className="daily-signal-choice-title" title={task.title}>{task.title}</span>
                <span className="daily-signal-choice-key">{task.key}</span>
                <span className="daily-signal-choice-state" aria-hidden="true">{selected ? "Picked" : "Add"}</span>
              </button>
            );
          })}
          {matching.length > RESULT_LIMIT && <Empty>Refine your search to see more matches.</Empty>}
        </div>}
    </div>
  );
}
