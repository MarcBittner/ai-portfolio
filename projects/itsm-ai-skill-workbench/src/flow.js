'use strict';
const platform = require('./platform');

// The other system saves the first ticket, then its reply is lost, and the flow retries.
function replay(version) {
  const tickets = [];
  let lose = true;
  const remote = {
    get: (url) => tickets.find((t) => url.endsWith(`correlation_id=${t.correlation_id}`)) || null,
    post: (url, body) => {
      const ticket = { id: `ALT-${7001 + tickets.length}`, ...body };
      tickets.push(ticket);
      if (lose) { lose = false; throw new Error('timeout'); }
      return ticket;
    },
  };
  const log = [
    { step: 'Trigger: priority 1 incident created', status: 'ok', detail: 'INC0041205' },
    { step: 'Skill: summarize incident', status: 'ok', detail: 'Summary added to the record' },
  ];
  for (let attempt = 1; attempt <= 2; attempt += 1) {
    try {
      const out = platform.runAlertStep(version, 'INC0041205', remote);
      log.push({ step: `REST step, attempt ${attempt}`, status: 'ok', detail: `Linked ${out.remote_id}` });
      break;
    } catch (error) {
      log.push({ step: `REST step, attempt ${attempt}`, status: 'failed', detail: 'No reply within 30 s' });
    }
  }
  return { version, log, tickets: tickets.map((t) => t.id), duplicates: tickets.length - 1, source: platform.source(`flow/create_alert_ticket_${version}.js`) };
}

module.exports = { replay };
