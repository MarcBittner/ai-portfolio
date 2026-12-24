import { useEffect, useMemo, useState } from 'react';
import type { Bench } from '../app/useBench';
import { diffLines } from '../bench/diff';
import { FILE_ORDER, type Files } from '../bench/sample';

export function CodePanel({ bench, file, setFile }: { bench: Bench; file: string; setFile: (path: string) => void }) {
  const [draft, setDraft] = useState<Files>(bench.round.files);
  const [diff, setDiff] = useState(false);
  useEffect(() => setDraft(bench.round.files), [bench.round.files]);
  const previous = bench.rounds[bench.at - 1];
  const showDiff = diff && previous !== undefined;
  const source = draft[file] ?? '';
  const lines = useMemo(() => (showDiff ? diffLines(previous.files[file] ?? '', source) : []), [showDiff, previous, file, source]);
  const edited = FILE_ORDER.filter((f) => draft[f] !== bench.round.files[f]);

  return (
    <>
      <h2>The change, round {bench.round.n}</h2>
      <p>Edit any file or paste your own, then run the checks. The PHP and the page run in your browser{bench.hasModel ? '. Files leave it only when you press “Send back to the agent”.' : ' and are sent nowhere.'}</p>
      <div className="tabs" role="group" aria-label="Files">
        {FILE_ORDER.map((f) => (
          <button key={f} type="button" aria-pressed={f === file} onClick={() => setFile(f)}>
            {f.split('/').pop()}{edited.includes(f) && ' (edited)'}{previous && previous.files[f] !== bench.round.files[f] && !edited.includes(f) && ' (changed)'}
          </button>
        ))}
      </div>
      <p className="path"><code>{file}</code>
        {previous && <label><input type="checkbox" checked={diff} onChange={(e) => setDiff(e.target.checked)} /> Show what changed since round {previous.n}</label>}
      </p>
      {showDiff ? (
        <pre className="diff" tabIndex={0}>{lines.map((l, i) => <span key={i} className={l.sign === '+' ? 'plus' : l.sign === '-' ? 'minus' : undefined}>{`${l.sign} ${l.text}\n`}</span>)}</pre>
      ) : (
        <textarea className="code" aria-label={file} spellCheck={false} wrap="off" value={source} maxLength={12_000} onChange={(e) => setDraft({ ...draft, [file]: e.target.value })} />
      )}
      <div className="row">
        <button type="button" className="main" disabled={bench.busy !== null} onClick={() => bench.runEdit(draft)}>Run the checks</button>
        <button type="button" disabled={!edited.length} onClick={() => setDraft(bench.round.files)}>Undo my edits</button>
      </div>
    </>
  );
}
