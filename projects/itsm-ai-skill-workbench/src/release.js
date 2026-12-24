'use strict';
const platform = require('./platform');
const { RESOLVED } = require('./data');

const VERSIONS = {
  '1.0': { redact: false, skipFailedAttempts: false },
  '1.1': { redact: true, skipFailedAttempts: true },
};
const SECRET = /(password|passcode|pin)\s*(is|:|=)\s*(?!\[removed\])\S+|[\w.+-]+@[\w-]+\.\w+/i;
const NEEDED = 0.85;

// The close notes are the answer key, so the version under test never sees them.
function releaseCheck(version) {
  const options = VERSIONS[version];
  const rows = RESOLVED.map((ticket) => {
    const context = platform.buildContext(RESOLVED, ticket.number, ['itil'], options);
    const text = platform.drafter(options).resolutionNotes(context.fields);
    const found = ticket.fix.every((part) => text.toLowerCase().includes(part.toLowerCase()));
    const leaked = SECRET.test(JSON.stringify(context.fields)) || SECRET.test(text);
    return { number: ticket.number, short_description: ticket.short_description, draft: text, recorded: ticket.close_notes, found, leaked, passed: found && !leaked };
  });
  const fixes = rows.filter((r) => r.found).length;
  const leaks = rows.filter((r) => r.leaked).length;
  return { version, rows, fixes, leaks, total: rows.length, publish: leaks === 0 && fixes / rows.length >= NEEDED, needed: NEEDED };
}

module.exports = { releaseCheck, VERSIONS };
