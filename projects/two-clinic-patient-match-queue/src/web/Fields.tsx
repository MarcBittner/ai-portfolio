import type { Field } from './api.js';

const WORD = { same: 'same', different: 'differs', missing: 'missing' };

const show = (label: string, value: string) => {
  if (!value) return 'none';
  if (label !== 'Born') return value;
  return new Date(`${value}T00:00:00Z`).toLocaleDateString('en-US', { timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric' });
};

export function Fields({ fields, clinics }: { fields: Field[]; clinics: string[] }) {
  return (
    <div className="scroll">
      <table className="fields">
        <thead>
          <tr><th>Field</th>{clinics.map((c, i) => <th key={i}>{c}</th>)}<th>Match?</th></tr>
        </thead>
        <tbody>
          {fields.map((f) => (
            <tr key={f.label} className={f.mark}>
              <th scope="row">{f.label}</th>
              <td>{show(f.label, f.a)}</td>
              <td>{show(f.label, f.b)}</td>
              <td className="mark">{WORD[f.mark]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
