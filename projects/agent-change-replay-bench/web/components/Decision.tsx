import type { Bench } from '../app/useBench';
import type { Judgement } from '../bench/judge';
import { RULE_TEXT, clientQuestion, mergeNote } from '../bench/notes';
import { FILE_ORDER, firstRound } from '../bench/sample';
import { CopyText } from './CopyText';

export function Decision({ bench, judged }: { bench: Bench; judged: Judgement }) {
  const q = judged.questions[0];
  if (!q) {
    const changed = FILE_ORDER.filter((f) => bench.round.files[f] !== firstRound[f]);
    return (
      <article className="evidence">
        <h2>Merge note</h2>
        <p className="why">Every check passes and nothing in these prices depends on an open question. This note says what was agreed, so the next person does not have to guess.</p>
        <CopyText label="Copy merge note" text={mergeNote(judged, bench.answers, changed, bench.round.n)} />
      </article>
    );
  }
  const { options, question } = RULE_TEXT[q.rule];
  return (
    <article className="evidence">
      <h2>The agent made a choice nobody agreed to</h2>
      <p className="why">{question} The brief does not say, and the code answers “{options[q.taken]!.toLowerCase()}”. It changes the price in {q.checks} of {judged.total} checks.</p>
      <h3>{q.example.buyer} opens {q.example.product}, quantity {q.example.quantity}</h3>
      <div className="choice">
        {Object.entries(options).map(([value, text]) => (
          <button key={value} type="button" disabled={bench.busy !== null} onClick={() => bench.answer(q.rule, value)}>
            <span>{text}</span><b>{q.example.prices[value]}</b><i>{value === q.taken ? 'This is what the code does now' : 'This needs another round'}</i>
          </button>
        ))}
      </div>
      <p className="note">Press the answer the client gives. If you do not have it yet, send this:</p>
      <CopyText label="Copy question for the client" text={clientQuestion(q)} />
    </article>
  );
}
