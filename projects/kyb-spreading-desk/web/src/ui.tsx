import { ReactNode } from "react";
import type { Outcome, StepStatus } from "./types";

export const money = (n: number | null | undefined) => (n === null || n === undefined ? "n/a" : n < 0 ? `(${Math.abs(n).toLocaleString("en-US")})` : n === 0 ? "—" : n.toLocaleString("en-US"));
export const x2 = (n: number | null | undefined) => (n === null || n === undefined ? "n/a" : `${n.toFixed(2)}x`);
export const pct1 = (n: number | null | undefined) => (n === null || n === undefined ? "n/a" : `${(n * 100).toFixed(1)}%`);

const OUT: Record<string, { label: string; cls: string }> = {
  cleared: { label: "Cleared", cls: "good" }, refer: { label: "Refer to analyst", cls: "warn" }, hold: { label: "Hold", cls: "hold" }, reject: { label: "Reject", cls: "bad" },
  rejected: { label: "Rejected by analyst", cls: "bad" },
};
export function OutcomeChip({ o, small }: { o: Outcome | string | null; small?: boolean }) {
  if (!o) return <span className="chip muted">not run</span>;
  const m = OUT[o] ?? { label: o, cls: "muted" };
  return <span className={`chip ${m.cls}${small ? " sm" : ""}`}>{m.label}</span>;
}

const ST: Record<string, string> = { pass: "good", review: "warn", hold: "hold", fail: "bad", degraded: "hold", skipped: "muted" };
export function StepDot({ s, title }: { s: StepStatus | string; title?: string }) {
  return <span className={`dot ${ST[s] ?? "muted"}`} title={title ?? s} />;
}

export function Card({ title, aside, children, className = "" }: { title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || aside) && (
        <header className="card-h">
          <h3>{title}</h3>
          <div>{aside}</div>
        </header>
      )}
      {children}
    </section>
  );
}

export function Btn({ children, onClick, kind = "", disabled, title, testid }: { children: ReactNode; onClick?: () => void; kind?: string; disabled?: boolean; title?: string; testid?: string }) {
  return (
    <button className={`btn ${kind}`} onClick={onClick} disabled={disabled} title={title} data-testid={testid}>
      {children}
    </button>
  );
}

export function Tabs<T extends string>({ items, value, onChange, label }: { items: [T, string][]; value: T; onChange: (v: T) => void; label?: string }) {
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {items.map(([k, t]) => (
        <button key={k} role="tab" aria-selected={value === k} className={value === k ? "on" : ""} onClick={() => onChange(k)}>
          {t}
        </button>
      ))}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function Code({ children }: { children: string }) {
  return <pre className="code">{children}</pre>;
}
