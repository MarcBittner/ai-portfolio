import type { Finding, StepView } from '../bench/judge';
import { ON_REQUEST } from '../bench/rules';

const FRAME = `<style>body{margin:0;font:15px/1.4 system-ui,sans-serif;color:#12232e}main{padding:14px 16px}h1{font-size:17px;margin:10px 0 2px}p{margin:0}
.who{font-size:12px;border-bottom:1px solid #d5dde2;padding-bottom:8px;color:#3d525f}.pack{color:#3d525f;font-size:13px}.price{font-size:30px;font-weight:700;margin:8px 0 10px}
button{font:inherit;font-size:13px;border:1px solid #12232e;background:#fff;border-radius:4px;padding:5px 10px}</style>`;

const Seam = ({ name, value, agreed, data = false }: { name: string; value: string; agreed: string; data?: boolean }) => (
  <li className={value === agreed ? 'good' : 'bad'}><span>{name}</span><b>{data && value === ON_REQUEST ? 'no answer' : value}</b><i>{value === agreed ? 'right' : 'wrong'}</i></li>
);

function View({ step, before, failed }: { step: StepView; before: StepView[]; failed: boolean }) {
  return (
    <li className={`view ${failed ? 'failed' : ''}`}>
      <div className="before">{before.map((e) => <p key={e.at}><time>{e.at}</time> {e.note}</p>)}</div>
      <p className="when"><time>{step.at}</time> {step.buyer} opens the page</p>
      {step.html
        ? <iframe sandbox="" title={`The page ${step.buyer} saw at ${step.at}`} srcDoc={FRAME + step.html} />
        : <pre className="message">{step.error ?? step.served}</pre>}
      <p className="agreed">{step.ok ? <>Agreed price: <b>{step.expected}</b></> : <>Should be <b>{step.expected}</b></>}</p>
      <ol className="seams">
        <Seam name="PHP" data value={step.php} agreed={step.expected} />
        <Seam name="GraphQL" data value={step.graphql} agreed={step.expected} />
        <Seam name="Page, empty cache" value={step.cold} agreed={step.expected} />
        <Seam name="Page as served" value={step.served} agreed={step.expected} />
      </ol>
      <p className="note">{step.note}</p>
    </li>
  );
}

export function Evidence({ finding, openFile }: { finding: Finding; openFile: (path: string) => void }) {
  const { example } = finding;
  return (
    <article className="evidence">
      <h2>{finding.title}</h2>
      <p className="why">{finding.why}</p>
      <p className="look">Start at {finding.look} in <code>{finding.file}</code>. <button type="button" onClick={() => openFile(finding.file)}>Open the file</button></p>
      {example.steps.length > 0 && (
        <>
          <h3>Replay of check {example.caseId}: {example.title}</h3>
          <ol className="replay">
            {example.steps.slice(0, example.failedStep + 1).map((step, i, steps) => step.kind === 'view' && (
              <View key={step.at} step={step} before={steps.slice(steps.findLastIndex((s, j) => j < i && s.kind === 'view') + 1, i)} failed={i === example.failedStep} />
            ))}
          </ol>
        </>
      )}
    </article>
  );
}
