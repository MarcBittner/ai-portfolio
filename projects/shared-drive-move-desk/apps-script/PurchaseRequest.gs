var LIMITS = { departmentHead: 1000, financeDirector: 5000 };
var APPROVERS = { lead: 'team-lead', head: 'department-head', finance: 'finance-director', cfo: 'cfo' };

function validateRequest_(r) {
  var errors = [];
  if (!String(r.vendor || '').trim()) errors.push('Vendor is required');
  if (!(Number(r.amount) > 0)) errors.push('Amount must be more than 0');
  if (Number(r.amount) > 2000 && !String(r.reason || '').trim()) errors.push('Give a business reason above $2,000');
  if (!/^\d{4}-\d{2}-\d{2}$/.test(r.neededBy || '')) errors.push('Needed-by date is required');
  return errors;
}

function approverFor_(amount, requesterRole) {
  var step = amount > LIMITS.financeDirector ? 'finance' : amount > LIMITS.departmentHead ? 'head' : 'lead';
  var order = ['lead', 'head', 'finance', 'cfo'];
  if (APPROVERS[step] === requesterRole) step = order[order.indexOf(step) + 1];
  return APPROVERS[step];
}

function isRush_(neededBy, today) {
  return (Date.parse(neededBy) - Date.parse(today)) / 86400000 < 3;
}

function decideRequest(r, today) {
  var errors = validateRequest_(r);
  if (errors.length) return { ok: false, errors: errors };
  return { ok: true, approver: approverFor_(Number(r.amount), r.requesterRole), rush: isRush_(r.neededBy, today) };
}

/* A leading =, +, - or @ would be read as a formula once it reaches the sheet. */
function cell_(value) {
  var s = String(value || '');
  return /^[=+\-@]/.test(s) ? "'" + s : s;
}

function submitRequest(r, today) {
  var result = decideRequest(r, today);
  if (!result.ok) return result;
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var sheet = SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('REQUEST_SHEET')).getSheetByName('Requests');
    var id = 'PR-' + ('000' + sheet.getLastRow()).slice(-4);
    var row = [id, today, cell_(r.vendor), Number(r.amount), cell_(r.reason), r.neededBy, result.approver, result.rush ? 'Rush' : '', 'Waiting'];
    sheet.appendRow(row);
    var mail = {
      to: result.approver + '@' + PropertiesService.getScriptProperties().getProperty('DOMAIN'),
      subject: (result.rush ? '[Rush] ' : '') + id + ': ' + r.vendor + ' $' + Number(r.amount).toFixed(2),
      body: 'Needed by ' + r.neededBy + '.\n' + (r.reason || 'No reason given.')
    };
    MailApp.sendEmail(mail);
    result.id = id;
    result.row = row;
    result.mail = mail;
    return result;
  } finally {
    lock.releaseLock();
  }
}
