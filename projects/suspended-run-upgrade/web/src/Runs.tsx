import type { Fate, State } from "./api";
import { GLYPH, groups, phase } from "./view";

export function Runs({ state, open, pick }: { state: State; open: number | null; pick: (run: number) => void }) {
  const list = groups(state);
  const now = phase(state);
  const steps = list.flatMap((g) => g.rows).reduce<string[]>((most, r) => (r.marks.length > most.length ? r.marks.map((m) => m.step) : most), []);
  const used = new Set(list.flatMap((g) => g.rows.flatMap((r) => r.marks.map((m) => m.fate))));
  const choose = (id: number) => {
    pick(id);
    if (matchMedia("(max-width: 1160px)").matches) requestAnimationFrame(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth", block: "start" }));
  };
  return (
    <section className="runs" aria-label="Runs">
      <div className="steps" aria-hidden="true">
        {steps.map((s) => (
          <span key={s}>{s}</span>
        ))}
      </div>
      {list.map((g) => (
        <div key={g.title} className={`group ${g.tone}`}>
          <h2>
            <b>{g.rows.length}</b> {g.title}
          </h2>
          {g.why && <p>{g.why}</p>}
          <ul>
            {g.rows.map((r) => (
              <li key={r.run.id}>
                <button className="row" aria-pressed={open === r.run.id} onClick={() => choose(r.run.id)}>
                  <span className="id">{r.run.id}</span>
                  <span className="line">
                    <b>{r.run.input.order ?? r.run.source}</b> {r.line}
                    {(now === "stopped" || now === "moving") && <i>{r.plan!.state === "checked" ? "not reached yet" : r.plan!.state === "started" ? "half done" : r.plan!.state === "stayed" ? "stays, checked" : r.plan!.state}</i>}
                    {now === "live" && r.run.version !== state.live && <i>version {r.run.version}</i>}
                  </span>
                  <span className="strip">
                    {steps.map((s) => {
                      const m = r.marks.find((x) => x.step === s);
                      return m ? <Cell key={s} step={s} fate={m.fate} /> : <span key={s} className="cell none" title={`${s}: not in version ${r.run.version}`} />;
                    })}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      ))}
      <p className="legend">
        {(Object.keys(GLYPH) as Fate[]).filter((f) => used.has(f)).map((f) => (
          <span key={f}>
            <Cell fate={f} /> {GLYPH[f][1]}
          </span>
        ))}
      </p>
    </section>
  );
}

export const Cell = ({ step, fate }: { step?: string; fate: Fate }) => (
  <span className={`cell ${fate}`} title={step && `${step}: ${GLYPH[fate][1]}`}>
    {GLYPH[fate][0]}
  </span>
);
