import { Select, TextInput } from '@trussworks/react-uswds';
import type { Answer } from './text';
import { statusText } from './text';
import type { CheckPartsFragment, Status } from './generated';

const mark: Record<Status, string> = { HOLDS: '✓', CONFIRM: '↻', FIX: '✕', OPEN: '○' };

export const StatusTag = ({ status }: { status: Status }) => (
  <span className={`tag ${status.toLowerCase()}`}><span aria-hidden="true">{mark[status]} </span>{statusText[status]}</span>
);

const word = { PASS: 'Passes', FAIL: 'Fails', WAITING: 'Waiting', NOT_NEEDED: 'Not needed' } as const;
const tone = { PASS: 'holds', FAIL: 'fix', WAITING: 'open', NOT_NEEDED: 'open' } as const;

export const Checks = ({ checks }: { checks: readonly CheckPartsFragment[] }) => (
  <ul className="checks">
    {checks.map((c) => (
      <li key={c.checkId}>
        <h3>{c.title} <span className={`tag ${tone[c.outcome]}`}>{word[c.outcome]}</span></h3>
        <p>{c.detail}</p>
        <p className="small"><strong>House rule:</strong> {c.rule}</p>
        <p className="small"><strong>Reads:</strong> {c.reads.join(', ')}</p>
      </li>
    ))}
  </ul>
);

export function ValueInput({ id, answer, value, onChange, describedBy, invalid }: {
  id: string; answer: Answer; value: string; onChange: (v: string) => void; describedBy?: string; invalid?: boolean;
}) {
  const same = { id, name: id, value, 'aria-describedby': describedBy, 'aria-invalid': invalid || undefined };
  if (answer.kind === 'CHOICE') {
    return (
      <Select {...same} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose one</option>
        {answer.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </Select>
    );
  }
  if (answer.kind === 'DATE') {
    return <input {...same} className="usa-input" type="date" min="2020-01-01" max="2060-12-31" onChange={(e) => onChange(e.target.value)} />;
  }
  return <TextInput {...same} type="text" inputMode={answer.kind === 'WHOLE' ? 'numeric' : 'decimal'} maxLength={20} onChange={(e) => onChange(e.target.value)} />;
}
