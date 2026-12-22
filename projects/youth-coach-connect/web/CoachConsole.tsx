import { useState } from 'react';
import type { CoachingRequest } from '../shared/types';

const DEFAULT_REPLY = 'Thanks for telling me. That is a lot for one week. Can we start with the exam that worries you most?';

function Row({ r, onReply }: { r: CoachingRequest; onReply: (id: string, text: string) => void }) {
  const [text, setText] = useState(DEFAULT_REPLY);
  return (
    <li className={r.urgent ? 'card urgent' : 'card'}>
      <p>
        <strong>{r.id}</strong> · {r.topic} · for the {r.assignedTo}
        {r.urgent && <span className="tag">Urgent: possible risk</span>}
      </p>
      <p>“{r.message}”</p>
      <p className="muted">
        Sent {new Date(r.createdAt).toLocaleTimeString()} · received {r.attempts === 1 ? 'once' : `${r.attempts} times, kept once`}
      </p>
      {r.reply ? (
        <p className="sent">Replied: {r.reply}</p>
      ) : (
        <>
          <textarea aria-label={`Reply to ${r.id}`} value={text} maxLength={500} rows={3} onChange={(e) => setText(e.target.value)} />
          <button onClick={() => onReply(r.id, text)}>Send reply</button>
        </>
      )}
    </li>
  );
}

export function CoachConsole({ requests, onReply }: { requests: CoachingRequest[]; onReply: (id: string, text: string) => void }) {
  if (!requests.length) return <p className="muted">No one is waiting. Ask for a coach on the phone.</p>;
  return (
    <ul>
      {requests.map((r) => (
        <Row key={r.id} r={r} onReply={onReply} />
      ))}
    </ul>
  );
}
