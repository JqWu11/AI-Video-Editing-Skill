import type { PanelQuotaWindow, SqlAnswer } from "@infinitary/contracts";

export const SPEND_QUERY = `
  SELECT SUM(cost) AS total, COUNT(cost) AS priced, COUNT(*) AS recorded
  FROM v_usage_v1
  WHERE at >= ? AND at < ?`;

// Settings → Usage defaults to 30 local calendar days, including today, and all work.
export function usagePeriod(now = new Date()) {
  const y = now.getFullYear();
  const m = now.getMonth();
  const d = now.getDate();
  return {
    start: new Date(y, m, d - 29).getTime(),
    end: new Date(y, m, d + 1).getTime(),
  };
}

export function readSpend(answer: SqlAnswer | null) {
  if (!answer || "refused" in answer || answer.truncated) return null;
  const row = answer.rows[0];
  if (!row || typeof row.priced !== "number" || typeof row.recorded !== "number") return null;
  return {
    total: typeof row.total === "number" && Number.isFinite(row.total) ? row.total : null,
    priced: row.priced,
    recorded: row.recorded,
  };
}

export function allowanceWindows(windows: PanelQuotaWindow[]) {
  return ([
    { label: "Session", names: /^(session|5[ -]?(h|hr|hours?))$/, seconds: 5 * 3600 },
    { label: "Weekly", names: /^(weekly|week|7[ -]?(d|days?))( \(all models\)| · all models)?$/, seconds: 7 * 86400 },
  ] as const).map(({ label, names, seconds }) => ({
    label,
    window: windows.find((w) => names.test(w.label.trim().toLowerCase()))
      ?? windows.find((w) => w.windowSeconds === seconds && !/opus|sonnet|spark|codex|extra|model/i.test(w.label)),
  }));
}

const resetDate = new Intl.DateTimeFormat("en-US", {
  month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
});
const weekday = new Intl.DateTimeFormat("en-US", { weekday: "short" });
const clock = new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit" });

export function resetLabel(window?: PanelQuotaWindow, now = new Date()) {
  const stamp = window?.resetsAtMs;
  if (typeof stamp === "number" && Number.isFinite(new Date(stamp).getTime())) {
    const date = new Date(stamp);
    const y = now.getFullYear();
    const m = now.getMonth();
    const d = now.getDate();
    const soon = stamp >= new Date(y, m, d).getTime() && stamp < new Date(y, m, d + 7).getTime();
    const day = soon ? weekday.format(date) : `${date.getMonth() + 1}/${date.getDate()}`;
    const time = clock.format(date).replace(/\s/g, "").toLowerCase();
    return { text: `${day} ${time}`, full: resetDate.format(date), iso: date.toISOString() };
  }
  return { text: window?.resetText ?? "–" };
}

const relativeAge = new Intl.RelativeTimeFormat("en-US", { numeric: "always" });
export function readingAge(measuredAt: number | undefined, now = Date.now()) {
  if (typeof measuredAt !== "number" || !Number.isFinite(measuredAt)) return "Last known reading";
  const minutes = Math.max(0, Math.floor((now - measuredAt) / 60_000));
  const age = minutes < 1 ? "less than a minute ago"
    : minutes < 60 ? relativeAge.format(-minutes, "minute")
    : minutes < 1440 ? relativeAge.format(-Math.floor(minutes / 60), "hour")
    : relativeAge.format(-Math.floor(minutes / 1440), "day");
  return `As of ${age}`;
}
