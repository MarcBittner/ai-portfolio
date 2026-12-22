import { funnel } from "@/lib/desk";

export const dynamic = "force-dynamic";

const show = (h: number | null) => (h === null ? "not yet" : h < 0.1 ? "under 6 min" : h < 48 ? `${h} h` : `${Math.round(h / 24)} days`);
const STEPS = [["draft", "First draft"], ["counsel", "Sent to counsel"], ["approved", "First approval"], ["published", "Published"]] as const;

export default async function Activation() {
  const rows = await funnel();
  return (
    <>
      <h1>Activation and time to value</h1>
      <p>Time from sign-up to each step, from the event log. This is the product team&apos;s view, so it reads across brands.</p>
      <div className="stats">
        {STEPS.map(([key, label]) => (
          <div className="card" key={key}><b>{rows.filter((r) => r[key] !== null).length} of {rows.length}</b><span>{label}</span></div>
        ))}
      </div>
      <div className="scroll">
        <table>
          <thead><tr><th>Brand</th>{STEPS.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.brand}><th>{r.brand}</th>{STEPS.map(([k]) => <td key={k}>{show(r[k])}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
