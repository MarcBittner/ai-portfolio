import type { Advice, Review, Settings } from "./types";
import { duration } from "./view";

const ADVICE: Record<Advice, string> = {
  take_back: "Take it back", contain: "Let them contain first", correct: "Keep, ask for a correction plan",
  stop: "One daily list, no case for each", keep: "Leave it with them",
};
const OPTION = { stop: "One daily list, no case for each", contain: "Let them contain first", take_back: "Take it back" };
const FIELDS: { key: Exclude<keyof Settings, "after_hours_cover">; label: string; min: number; max: number; step: number }[] = [
  { key: "hours_per_week", label: "Hours a week our team can give", min: 0, max: 80, step: 0.5 },
  { key: "minutes_per_case", label: "Minutes one case takes us", min: 1, max: 600, step: 5 },
  { key: "automation_percent", label: "Share our automation handles (%)", min: 0, max: 100, step: 10 },
  { key: "false_containments", label: "False alarms we accept acting on", min: 0, max: 1000, step: 1 },
  { key: "noise_ceiling_percent", label: "Incident rate we accept in a daily list (%)", min: 1, max: 50, step: 1 },
];

export function Plan({ review, settings, set }: { review: Review; settings: Settings; set: (s: Settings) => void }) {
  const p = review.plan;
  return (
    <section>
      <h2>Who should handle which alert next month</h2>
      <p>These changes would have removed <b>{duration(p.recovered)}</b> of waiting in this month's real incidents, for{" "}
        <b>{p.hours_used} of your {p.hours_free} hours</b> a week.
        {p.hours_wanted > p.hours_used && ` Everything worth taking back would need ${p.hours_wanted} hours.`}
        {" "}One change per alert type, so next month shows whether it worked.</p>
      <div className="settings">
        {FIELDS.map((f) => (
          <label key={f.key}>{f.label}
            <input type="number" min={f.min} max={f.max} step={f.step} defaultValue={settings[f.key]}
              onChange={(e) => {
                const v = e.target.valueAsNumber;
                const whole = f.key === "hours_per_week" || f.key === "noise_ceiling_percent" ? v : Math.round(v);
                if (v >= f.min && v <= f.max) set({ ...settings, [f.key]: whole });
              }}
              onBlur={(e) => { e.target.value = String(settings[f.key]); }} />
          </label>))}
        <label className="check">
          <input type="checkbox" checked={settings.after_hours_cover}
            onChange={(e) => set({ ...settings, after_hours_cover: e.target.checked })} />
          We have night and weekend cover
        </label>
      </div>
      <div className="scroll">
        <table className="plan">
          <thead><tr><th>Alert type</th><th>Cases</th><th>Incidents</th><th>Late by them</th><th>Late by us</th><th>Advice</th></tr></thead>
          <tbody>
            {p.types.map((t) => (
              <tr key={t.alert_type}>
                <td className="type">{t.alert_type}</td><td data-label="Cases">{t.cases}</td><td data-label="Incidents">{t.incidents}</td>
                <td data-label="Late by them">{t.their_late ? duration(t.their_late) : "none"}</td><td data-label="Late by us">{t.our_late ? duration(t.our_late) : "none"}</td>
                <td className="advice"><b className={t.advice}>{ADVICE[t.advice]}</b><p>{t.because}</p>
                  <details><summary>What was weighed</summary>
                    <ul>{t.options.map((o) => (
                      <li key={o.key}><b>{OPTION[o.key]}</b>, {o.allowed ? "possible" : "ruled out"}: {o.why}</li>))}</ul>
                  </details></td>
              </tr>))}
          </tbody>
        </table>
      </div>
      <p className="source">Late means past the contract limit for them, and past our own containment target for us. Only real
        incidents count. Taking a type back assumes we would meet the same limit ourselves.</p>
    </section>
  );
}
