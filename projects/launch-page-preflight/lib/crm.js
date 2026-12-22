import { CRM_FIELDS } from './data.js';

const SAMPLE = { first: 'Sam', last: 'Rivera', email: 'sam@example.com', role: 'Platform engineer', company: 'Example Labs' };

// Mirrors the shape of a Salesforce web-to-lead post. Nothing leaves this server.
export function testLead(page) {
  const form = page.components.find((c) => c.type === 'form');
  if (!form) return { ok: false, error: 'This page has no form.', sent: {}, dropped: [], events: [] };
  const sent = { lead_source: `web:${page.id}` };
  const dropped = [];
  for (const f of form.fields) {
    const value = SAMPLE[f.name] ?? 'test';
    if (CRM_FIELDS.includes(f.crm)) sent[f.crm] = value;
    else dropped.push({ field: f.label, value });
  }
  const error = sent.email ? '' : 'Rejected: no email address.';
  const events = form.event && !error ? [{ name: form.event, page_id: page.id }] : [];
  return { ok: !error && !dropped.length && events.length > 0, error, sent, dropped, events };
}
