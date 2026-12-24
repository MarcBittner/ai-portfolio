import type { CheckResult, Example, Mode } from "./api";

export const SITUATIONS: { mode: Mode; name: string; short: string }[] = [
  { mode: "alone", name: "One request alone", short: "what the agent's test did" },
  { mode: "together", name: "Two different requests at once", short: "request A and request B" },
  { mode: "twice", name: "The same request twice at once", short: "a double tap" },
  { mode: "resent", name: "The server dies, the app sends it again", short: "once after each step" },
];

export const worst = (r: CheckResult): Mode =>
  SITUATIONS.find((s) => r.modes[s.mode].broken)?.mode ?? SITUATIONS.find((s) => r.modes[s.mode].errors)?.mode ?? (r.modes.together.orders ? "together" : "alone");

export function headline(r: CheckResult): { tone: "bad" | "warn" | "good" | "plain"; title: string; text: string } {
  const all = Object.values(r.modes);
  const orders = all.reduce((n, m) => n + m.orders, 0);
  const broken = all.reduce((n, m) => n + m.broken, 0);
  const errors = all.reduce((n, m) => n + m.errors, 0);
  if (orders === 1 && r.verdict === "holds")
    return { tone: "plain", title: "One request alone: the rules hold", text: "This is all the agent's test looked at. Press Check every order to see what two requests do." };
  if (r.verdict === "broken") return { tone: "bad", title: "Do not approve", text: `${broken} of ${orders} orders break a rule.` };
  if (r.verdict === "errors") {
    const retry = all.flatMap((m) => m.errorCodes).every((c) => c === "40001" || c === "40P01");
    return { tone: "warn", title: "Not yet: some callers get an error", text: `The rules hold in ${orders} orders, but in ${errors} of them a caller gets a 500. ${retry ? "PostgreSQL stopped one request so that the other could finish. The handler has to try again." : "The steps below show the error."}` };
  }
  if (r.verdict === "incomplete")
    return { tone: "warn", title: "No failure found, but not proven", text: `${orders} orders were tried and more are possible. The check stops at 400 orders a situation or 25 seconds. A shorter handler has fewer orders.` };
  return { tone: "good", title: "Holds in every order", text: `${orders} orders tried, none breaks a rule. This covers two requests and these rows, not more.` };
}

const count = (n: number, of: number) => (of ? String(n) : "–");

export function Situations({ result, shown, onShow }: { result: CheckResult; shown: Mode; onShow: (m: Mode) => void }) {
  return (
    <div className="scroll">
      <table className="situations">
        <thead>
          <tr><th>Situation</th><th className="num">Orders tried</th><th className="num">Break a rule</th><th className="num">Someone waits</th><th className="num">Caller gets an error</th></tr>
        </thead>
        <tbody>
          {SITUATIONS.map(({ mode, name, short }) => {
            const m = result.modes[mode];
            return (
              <tr key={mode} className={mode === shown ? "on" : ""}>
                <td>
                  {m.orders ? <button className="link" aria-pressed={mode === shown} onClick={() => onShow(mode)}>{name}</button> : <span className="dim">{name}</span>}
                  <small>{short}</small>
                </td>
                <td className="num">{m.orders ? `${m.orders}${m.complete ? "" : "+"}` : "–"}</td>
                <td className={`num ${m.broken ? "red" : ""}`}>{count(m.broken, m.orders)}</td>
                <td className="num">{count(m.waits, m.orders)}</td>
                <td className={`num ${m.errors ? "amber" : ""}`}>{count(m.errors, m.orders)}{m.errorCodes.length ? ` (${m.errorCodes.join(", ")})` : ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const row = (r: Record<string, unknown>) => Object.entries(r).map(([k, v]) => `${k} = ${typeof v === "object" ? JSON.stringify(v) : v}`).join(", ");

export function Timeline({ mode, example }: { mode: Mode; example: Example }) {
  const name = SITUATIONS.find((s) => s.mode === mode)!.name;
  const second = mode === "resent" ? "A, sent again" : mode === "twice" ? "Request B, the same as A" : "Request B";
  const intro = example.broken.length ? "The simplest order that breaks a rule" : "One of the orders that hold";
  return (
    <section className="timeline" aria-label="One order, step by step">
      <h3>{intro} <span className="dim">· {name}</span></h3>
      <div className="lanes">
        <div className="lane-head a">Request A</div>
        {mode !== "alone" && <div className="lane-head b">{second}</div>}
      </div>
      <ol>
        {example.log.map((l, i) => (
          <li key={i} className={`${l.who === "A" ? "a" : "b"} ${l.kind} ${mode === "alone" ? "wide" : ""}`}>
            <span className="n">{i + 1}</span>
            <div>
              <code>{l.kind === "resumes" ? `goes on: ${l.text}` : l.text}</code>
              {l.detail && <small>{l.kind === "answer" ? "" : "→ "}{l.detail}</small>}
            </div>
          </li>
        ))}
      </ol>
      {example.broken.map((b) => (
        <p key={b.rule} className="broken"><b>Broken: {b.rule}</b><small>{b.rows.map(row).join(" · ")}</small></p>
      ))}
    </section>
  );
}
