import React, { useEffect, useState } from 'react';

async function api(method, path, body) {
  const r = await fetch(path, { method, headers: { 'content-type': 'application/json' }, body: body && JSON.stringify(body) });
  const json = await r.json();
  return { status: r.status, ok: r.ok, json };
}

function Finding({ f, comments, onComment }) {
  const [text, setText] = useState('');
  const mine = comments.filter((c) => c.findingId === f.id);
  return (
    <div className={`finding ${mine.length ? 'answered' : ''}`} data-testid={`finding-${f.id}`}>
      <span className={`sev ${f.severity}`}>{f.severity}</span> <b>{f.file}:{f.line}</b> <code>{f.rule}</code>
      {f.code && <div><code>{f.code}</code></div>}
      <div>{f.message}</div>
      <div><i>Suggestion:</i> {f.advice}</div>
      {mine.map((c) => <div className="comment" key={c.id}>{c.author}: {c.body}</div>)}
      {f.severity !== 'nit' && !mine.length && (
        <div>
          <input aria-label={`comment on ${f.id}`} value={text} onChange={(e) => setText(e.target.value)} placeholder="Mentoring comment: say why, not only what" />
          <button className="alt" onClick={() => { onComment(f.id, text); setText(''); }}>Add comment</button>
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [samples, setSamples] = useState([]);
  const [tpl, setTpl] = useState(null);
  const [title, setTitle] = useState('');
  const [diff, setDiff] = useState('');
  const [review, setReview] = useState(null);
  const [msg, setMsg] = useState(null);
  const [doc, setDoc] = useState(null);
  const [saved, setSaved] = useState(null);

  useEffect(() => { api('GET', '/api/samples').then(({ json }) => { setSamples(json.samples); setTpl(json.docTemplate); }); }, []);

  const flash = (kind, text) => setMsg({ kind, text });
  const load = (s) => { setTitle(s.title); setDiff(s.diff); setReview(null); setSaved(null); setMsg(null); };

  async function run() {
    const r = await api('POST', '/api/reviews', { title, diff, author: 'junior.dev' });
    if (!r.ok) return flash('err', `${r.json.field}: ${r.json.message}`);
    setReview(r.json); setMsg(null);
  }
  async function comment(findingId, body) {
    const r = await api('POST', `/api/reviews/${review.id}/comments`, { findingId, body, author: 'senior.reviewer' });
    if (!r.ok) return flash('err', `${r.json.field}: ${r.json.message}`);
    setReview(r.json); setMsg(null);
  }
  async function decide(decision) {
    const r = await api('POST', `/api/reviews/${review.id}/decision`, { decision });
    if (!r.ok) return flash('err', `Refused (HTTP ${r.status}): ${r.json.message} Open: ${r.json.open.join(', ')}`);
    setReview(r.json); flash('ok', `Recorded: ${decision}`);
  }
  async function saveDoc() {
    const r = await api('POST', '/api/design-docs', { ...(doc ?? tpl), reviewId: review?.id });
    if (!r.ok) return flash('err', `${r.json.field}: ${r.json.message}`);
    const a = await api('POST', `/api/design-docs/${r.json.id}/accept`);
    setSaved(a.json); flash('ok', `Decision ${a.json.id} accepted and linked to ${review.id}`);
  }

  const step = !review ? 1 : review.decision === 'approve' ? (saved ? 5 : 4) : 3;
  const labels = ['Load a pull request', 'Run the review', 'Mentor on each finding', 'Approve', 'Record the decision'];
  const d = doc ?? tpl;

  return (
    <main>
      <h1>PR review and mentoring desk</h1>
      <p className="lead">A React front end on a Node API: review a change, teach on every serious finding, and write the design decision down. Approval is refused while a blocker or major finding has no mentoring comment.</p>
      <ol className="steps">{labels.map((l, i) => <li key={l} className={i + 1 < step ? 'done' : i + 1 === step ? 'now' : ''}>{i + 1}. {l}</li>)}</ol>

      <section className="card">
        <b>1. Pull request</b>
        <div>{samples.map((s) => <button key={s.id} className="alt" onClick={() => load(s)}>Load: {s.title}</button>)}</div>
        <label htmlFor="t">Title</label><input id="t" value={title} onChange={(e) => setTitle(e.target.value)} />
        <label htmlFor="d">Unified diff</label><textarea id="d" className="diff" value={diff} onChange={(e) => setDiff(e.target.value)} />
        <button onClick={run} disabled={!title || !diff}>Run review</button>
      </section>

      {msg && <div className={`banner ${msg.kind}`} role="status">{msg.text}</div>}

      {review && (
        <section className="card">
          <b>2. Review {review.id}</b> ({review.findings.length} findings, {review.open.length} need an answer)
          {review.findings.length === 0 && <div className="banner ok">No findings. Approve.</div>}
          {review.findings.map((f) => <Finding key={f.id} f={f} comments={review.comments} onComment={comment} />)}
          <button onClick={() => decide('approve')}>Approve</button>
          <button className="alt" onClick={() => decide('request-changes')}>Request changes</button>
          {review.decision && <span> Decision: <b>{review.decision}</b></span>}
        </section>
      )}

      {review?.decision === 'approve' && d && (
        <section className="card">
          <b>3. Design decision</b>
          {['title', 'context', 'decision', 'alternatives', 'consequences'].map((k) => (
            <div key={k}><label htmlFor={`doc-${k}`}>{k}</label><textarea id={`doc-${k}`} style={{ height: 50 }} value={d[k]} onChange={(e) => setDoc({ ...d, [k]: e.target.value })} /></div>
          ))}
          <button onClick={saveDoc} disabled={!!saved}>Save and accept</button>
          {saved && <span> Status: <b>{saved.status}</b> (id {saved.id})</span>}
        </section>
      )}
      <p className="lead">API description: <a href="/api/openapi.json">/api/openapi.json</a></p>
    </main>
  );
}
