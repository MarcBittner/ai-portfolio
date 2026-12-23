function grantsOn_(fileId) {
  var out = {};
  Drive.Permissions.list(fileId, { supportsAllDrives: true, fields: 'permissions(emailAddress,role)' })
    .permissions.forEach(function (p) { out[p.emailAddress] = p.role; });
  return out;
}

function compareAccess_(want, have) {
  var diffs = [];
  Object.keys(want).forEach(function (e) {
    if (!have[e]) diffs.push(e + ' is missing');
    else if (have[e] !== want[e]) diffs.push(e + ' has ' + have[e] + ', should have ' + want[e]);
  });
  Object.keys(have).forEach(function (e) { if (!want[e]) diffs.push(e + ' should not have access'); });
  return diffs;
}

/* Reads Drive again and compares it with the SharePoint inventory; it does not trust the run log. */
function verifyMove(job, decisions, handled) {
  var state = loadState_();
  var intended = intendedAccess(job.inventory, decisions);
  var findings = [];
  var matched = 0;
  var checked = 0;
  var driveDiffs = state.driveId ? compareAccess_(intended.site, grantsOn_(state.driveId)) : [];
  var onDrive = state.driveId ? grantsOn_(state.driveId) : {};
  /* A grant missing from the drive itself is reported once, not again on every folder under it. */
  var unshared = Object.keys(intended.site).filter(function (e) { return !onDrive[e]; });
  job.inventory.items.slice(0, state.cursor).forEach(function (item) {
    if (handled[item.id]) return;
    var file = state.ids[item.id] ? findBySource_(item.id) : null;
    if (!file) {
      var why = state.problems[item.id] || 'Not found in Drive';
      var byHand = !!NO_EQUIVALENT[item.name.split('.').pop().toLowerCase()];
      findings.push({ id: item.id, path: item.path, what: why, fix: byHand ? 'by-hand' : 'recopy' });
      return;
    }
    if (item.type === 'file') {
      checked++;
      if (Number(file.size) !== item.size) {
        findings.push({ id: item.id, path: item.path, what: 'Size differs: SharePoint ' + item.size + ' bytes, Drive ' + file.size, fix: 'recopy' });
      } else if (file.md5Checksum !== file.appProperties.md5) {
        findings.push({ id: item.id, path: item.path, what: 'Checksum differs from the bytes downloaded', fix: 'recopy' });
      } else {
        matched++;
      }
    } else if (item.grants) {
      var want = {};
      Object.keys(intended[item.id]).forEach(function (e) {
        if (unshared.indexOf(e) === -1) want[e] = intended[item.id][e];
      });
      var diffs = compareAccess_(want, grantsOn_(file.id));
      if (diffs.length) findings.push({ id: item.id, path: item.path, what: 'Access: ' + diffs.join('; '), fix: 'by-hand' });
    }
  });
  if (driveDiffs.length) findings.push({ id: 'site', path: '/', what: 'Access: ' + driveDiffs.join('; '), fix: 'admin' });
  return { findings: findings, matched: matched, checked: checked, seen: state.cursor, total: job.inventory.items.length };
}

function recopy(job, itemId) {
  var state = loadState_();
  var item = job.inventory.items.filter(function (i) { return i.id === itemId; })[0];
  if (!item) throw new Error('Unknown item');
  var log = [];
  var existing = findBySource_(item.id);
  if (existing) {
    var blob = fetchSource_(job, item);
    Drive.Files.update({ appProperties: { spId: item.id, md5: md5_(blob) } }, existing.id, blob, { supportsAllDrives: true });
    state.ids[item.id] = existing.id;
  } else {
    state.ids[item.id] = copyItem_(job, item, item.parent ? state.ids[item.parent] : state.driveId, log).id;
  }
  delete state.problems[item.id];
  saveState_(state);
  return log;
}
