import type { PanelProps, PanelQuotaProvider, PanelQuotaSnapshot, SqlAnswer } from "@infinitary/contracts";
import { Empty, MicroLabel, QuotaMicroMeter } from "@infinitary/ui";
import { useEffect, useState } from "react";
import { allowanceWindows, readSpend, readingAge, resetLabel, SPEND_QUERY, usagePeriod } from "./usage";
import css from "./panel.css";

const PROVIDERS = [{ id: "codex", name: "Codex" }, { id: "claude", name: "Claude" }] as const;
const dollars = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const count = new Intl.NumberFormat("en-US");
const meterLayout = { gridTemplateColumns: "minmax(54px, 1fr) 56px 4ch" };

function Account({ name, provider }: { name: string; provider?: PanelQuotaProvider }) {
  const rows = allowanceWindows(provider?.windows ?? []);
  const hasAllowance = rows.some(({ window }) => window);
  const title = provider?.accountLabel ? `${name} · ${provider.accountLabel}` : name;
  return (
    <section className="agent-usage-account" aria-label={title}>
      <div className="agent-usage-account-head">
        <MicroLabel>{title}</MicroLabel>
        {hasAllowance && <span className="agent-usage-caption" aria-hidden="true">Resets</span>}
      </div>
      {hasAllowance ? rows.map(({ label, window }) => {
        const reset = resetLabel(window);
        const percent = window?.percentRemaining;
        return (
          <div className="agent-usage-line" key={label} data-stale={provider?.stale || undefined}>
            <QuotaMicroMeter label={label} percentRemaining={Number.isFinite(percent) ? percent : undefined}
              pace={window?.pace} resetText={window?.resetText} stale={provider?.stale} style={meterLayout} />
            {reset.iso ? <time className="agent-usage-reset" dateTime={reset.iso} title={`Resets ${reset.full}`} aria-label={`Resets ${reset.full}`}>{reset.text}</time>
              : <span className="agent-usage-reset">{reset.text}</span>}
          </div>
        );
      }) : <Empty>{provider?.detail || (provider?.status === "auth_required" ? "Sign in again" : "No allowance reading")}</Empty>}
      {provider?.stale && <span className="agent-usage-caption">{readingAge(provider.measuredAt)}</span>}
    </section>
  );
}

export default function Panel({ reads, rail }: PanelProps) {
  const [snapshot, setSnapshot] = useState<PanelQuotaSnapshot>(null);
  const [answer, setAnswer] = useState<SqlAnswer | null>(null);
  const [period, setPeriod] = useState(usagePeriod);
  useEffect(() => reads.subscribe("quota.snapshot", setSnapshot), [reads]);
  useEffect(() => reads.subscribe("sql", { sql: SPEND_QUERY, params: [period.start, period.end] }, setAnswer), [reads, period]);
  useEffect(() => {
    const timer = setTimeout(() => setPeriod(usagePeriod()), Math.max(1, period.end - Date.now()));
    return () => clearTimeout(timer);
  }, [period]);

  const spend = readSpend(answer);
  const amount = spend?.total != null ? dollars.format(spend.total) : null;
  useEffect(() => {
    if (!rail) return;
    rail.summarize(amount ? [{ text: `${amount} est. · 30 days` }] : null);
  }, [amount, rail]);

  return (
    <div className="agent-usage">
      <style>{css}</style>
      {PROVIDERS.map(({ id, name }) => {
        const accounts = snapshot?.providers.filter((provider) => provider.provider === id) ?? [];
        return (
          <div className="agent-usage-provider" key={id}>
            {accounts.length ? accounts.map((provider, index) => (
              <Account key={`${provider.accountLabel ?? name}:${index}`} name={name} provider={provider} />
            )) : <Account name={name} />}
            {id === "codex" && (
              <div className="agent-usage-line agent-usage-credit">
                <span>Credit balance</span><span>Not available</span>
              </div>
            )}
          </div>
        );
      })}
      {spend && (
        <section className="agent-usage-spend" aria-label="Estimated spend">
          <div className="agent-usage-line">
            <span>{amount && spend.priced < spend.recorded ? "Known spend estimate" : "Estimated spend"}</span>
            <span className="agent-usage-amount">{amount ?? "–"}</span>
          </div>
          <span className="agent-usage-caption">
            {spend.recorded === 0 ? "No usage in the last 30 days" : "Last 30 days · at list price"}
          </span>
          {spend.priced < spend.recorded && (
            <span className="agent-usage-caption"><span className="agent-usage-mono">{count.format(spend.priced)} of {count.format(spend.recorded)}</span> records priced</span>
          )}
        </section>
      )}
    </div>
  );
}
