'use strict';
const inc = (number, short_description, description, category, impact, urgency, group, work_notes, extra = {}) => ({
  number, short_description, description, category, impact, urgency, assignment_group: group,
  work_notes, comments: 'Caller asked for an update.', state: 'in_progress', priority: '', caller_phone: '555-201-4477', ...extra,
});

const OPEN = [
  inc('INC0041201', 'VPN drops every few minutes', 'Remote user loses the VPN tunnel about every five minutes since Monday.', 'network', '2', '2', 'Service Desk',
    'Reinstalled the VPN client, no change.\nUser says password: Harbor!2291 still works on webmail.\nFixed by setting the adapter power saving option to off; tunnel held for two hours.'),
  inc('INC0041202', 'Sales order screen times out', 'The order entry screen times out for the whole sales team.', 'software', '1', '2', 'Service Desk',
    'Cleared browser cache, did not help.\nTrace shows the nightly price load still running at 09:00.\nConfirmed the price load was stuck; restarted the scheduled job and the screen opens in 2 seconds.'),
  inc('INC0041203', 'New hire cannot open the shared drive', 'Access denied on the finance shared drive for a new starter.', 'access', '3', '2', 'Service Desk',
    'Checked the drive mapping, ruled out.\nAsked jo.alvarez@example.com to approve the group request.'),
  inc('INC0041204', 'Printer queue stuck on floor 3', 'Jobs stay in the queue and nothing prints.', 'hardware', '3', '3', 'Service Desk',
    'Power cycled the printer, no change.\nFixed by restarting the print spooler and removing one corrupt job.'),
  inc('INC0041205', 'Phishing mail with a password prompt', 'Several users received a mail asking them to sign in again.', 'security', '1', '1', 'Service Desk',
    'Blocked the sender domain.\nTwo users entered credentials; sessions not yet revoked.'),
];

const res = (number, short_description, description, work_notes, fix) => ({
  ...inc(number, short_description, description, 'software', '3', '3', 'Service Desk', work_notes), state: 'resolved', close_notes: fix.join(' '), fix,
});

const RESOLVED = [
  res('INC0038801', 'Outlook asks for password repeatedly', 'Sign-in prompt returns every minute.', 'Recreated the profile, did not help.\nFixed by removing the stale entry in Credential Manager.', ['Credential Manager']),
  res('INC0038802', 'Laptop will not dock', 'External screens stay black on the dock.', 'Swapped the cable, no change.\nUser shared passcode: 884213 to unlock.\nFixed by updating the dock firmware.', ['dock firmware']),
  res('INC0038803', 'Report export fails', 'Export to spreadsheet ends with an error.', 'Retried in another browser, still failing.\nFixed by raising the export row limit property.', ['export row limit']),
  res('INC0038804', 'Softphone has no audio', 'Caller cannot be heard.', 'Rebooted, no change.\nConfirmed the wrong microphone was selected and set the headset as default.', ['headset']),
  res('INC0038805', 'Email bounces to a supplier', 'Messages to one domain return undelivered.', 'Contact is pat.kim@example.org.\nAsked supplier, ruled out their filter.\nFixed by adding the new mail gateway to the SPF record.', ['SPF record']),
  res('INC0038806', 'MFA prompt never arrives', 'Push notification does not reach the phone.', 'Resent the push, no change.\nFixed by re-registering the authenticator app.', ['authenticator']),
  res('INC0038807', 'Intranet page loads blank', 'Home page is white for one department.', 'Cleared cache, did not help.\nDisabled the old proxy auto-config and the page loads.', ['proxy']),
  res('INC0038808', 'Scanner sends files to the wrong folder', 'Scans land in another team folder.', 'Resolved by correcting the folder path in the scanner address book.', ['address book']),
];

const SEED_FEEDBACK = [
  ['category', true, ''], ['category', true, ''], ['category', true, ''], ['category', false, 'Software, not network'],
  ['assignment_group', true, ''], ['assignment_group', false, 'Network team has no on-call for this site'],
  ['assignment_group', false, 'Goes to the applications team'], ['urgency', true, ''], ['urgency', true, ''],
  ['next_step', true, ''], ['next_step', false, 'Step already tried in the work notes'],
].map(([field, accepted, reason]) => ({ field, accepted, reason }));

module.exports = { OPEN, RESOLVED, SEED_FEEDBACK };
