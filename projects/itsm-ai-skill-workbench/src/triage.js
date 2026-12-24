'use strict';
const ROUTES = [
  { words: /vpn|network|tunnel|wifi/i, category: 'network', group: 'Network Operations', step: 'Check the adapter power settings and the tunnel log.' },
  { words: /screen|order|report|export|intranet/i, category: 'software', group: 'Business Applications', step: 'Check scheduled jobs running at the time of the fault.' },
  { words: /access|drive|sign in|mfa/i, category: 'access', group: 'Identity and Access', step: 'Confirm the access request and its approver.' },
  { words: /print|laptop|dock|scanner/i, category: 'hardware', group: 'Desktop Support', step: 'Check the queue or driver before swapping hardware.' },
  { words: /phishing|credential|malware/i, category: 'security', group: 'Security Operations', step: 'Revoke the sessions of users who signed in, then block the sender.' },
];

function propose(incident) {
  const text = `${incident.short_description} ${incident.description}`;
  const security = ROUTES[ROUTES.length - 1];
  const route = security.words.test(text) ? security : ROUTES.find((r) => r.words.test(text)) || ROUTES[1];
  const urgency = /whole|team|several|every/i.test(text) ? '1' : incident.urgency;
  return [
    { field: 'category', value: route.category, why: 'Words in the description match this category.' },
    { field: 'assignment_group', value: route.group, why: `This group owns ${route.category} incidents.` },
    { field: 'urgency', value: urgency, why: urgency === '1' ? 'The description says more than one person is affected, or it keeps happening.' : 'No sign of wider impact; left as it was.' },
    { field: 'next_step', value: route.step, why: 'The usual first check for this category.' },
  ];
}

module.exports = { propose, ROUTES };
