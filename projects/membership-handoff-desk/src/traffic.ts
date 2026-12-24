import { TODAY } from './domain.js';
import { ingest, sign, type Workspace } from './pipeline.js';

const ev = (id: string, type: string, member: string) => JSON.stringify({ id, type, member, at: TODAY });

export function morningTraffic(): { body: string; forged?: boolean }[] {
  const order = ev('evt-02', 'order.paid', 'M-2001');
  const renewal = ev('evt-06', 'renewal.paid', 'M-1002');
  return [
    { body: ev('evt-01', 'lead.captured', 'M-2001') },
    { body: order },
    { body: order },
    { body: ev('evt-04', 'exam.passed', 'M-2002') },
    { body: ev('evt-05', 'order.paid', 'M-2002') },
    { body: renewal },
    { body: renewal },
    { body: ev('evt-08', 'renewal.paid', 'M-1004') },
    { body: ev('evt-09', 'exam.passed', 'M-1007') },
    { body: ev('evt-10', 'order.paid', 'M-2003'), forged: true },
    { body: JSON.stringify({ id: 'evt-11', type: 'exam.passed', at: TODAY }) },
    { body: ev('evt-12', 'renewal.paid', 'M-1003') },
  ];
}

export function sendTraffic(ws: Workspace): void {
  if (ws.trafficSent) return;
  ws.trafficSent = true;
  for (const t of morningTraffic()) ingest(ws, t.body, sign(t.forged ? 'not-the-secret' : ws.secret, t.body));
}
