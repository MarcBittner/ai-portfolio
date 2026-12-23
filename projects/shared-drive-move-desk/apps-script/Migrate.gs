/* An Apps Script execution is stopped at 6 minutes; stop early and leave a checkpoint. */
var BUDGET_MS = 5 * 60 * 1000;
var RETRY_CODES = [429, 500, 502, 503];
var FOLDER_MIME = 'application/vnd.google-apps.folder';
var NO_EQUIVALENT = {
  aspx: 'SharePoint page: rebuild it in Google Sites',
  onetoc2: 'OneNote notebook: export the pages to Docs by hand'
};

function nowMs_() { return Date.now(); }

function withBackoff_(label, log, fn) {
  for (var attempt = 1; ; attempt++) {
    try {
      return fn();
    } catch (e) {
      if (attempt >= 5 || RETRY_CODES.indexOf(e.code) === -1) throw e;
      log.push('retry ' + attempt + ' for ' + label + ': ' + e.message);
      Utilities.sleep(Math.pow(2, attempt) * 500);
    }
  }
}

function findBySource_(sourceId) {
  var found = Drive.Files.list({
    q: "appProperties has { key='spId' and value='" + sourceId + "' } and trashed = false",
    corpora: 'allDrives', includeItemsFromAllDrives: true, supportsAllDrives: true,
    fields: 'files(id,name,size,md5Checksum,appProperties,parents)'
  }).files;
  return found.length ? found[0] : null;
}

function fetchSource_(job, item) {
  var res = UrlFetchApp.fetch('https://graph.microsoft.com/v1.0/drives/' + job.libraryId + '/items/' + item.id + '/content', {
    headers: { Authorization: 'Bearer ' + PropertiesService.getScriptProperties().getProperty('GRAPH_TOKEN') },
    muteHttpExceptions: true
  });
  var code = res.getResponseCode();
  if (code !== 200) {
    var err = new Error(code === 423 ? 'Checked out in SharePoint (423): check it in, then recopy' : 'SharePoint answered ' + code);
    err.code = code;
    throw err;
  }
  return res.getBlob();
}

function md5_(blob) {
  return Utilities.computeDigest(Utilities.DigestAlgorithm.MD5, blob.getBytes())
    .map(function (b) { return ('0' + (b & 0xff).toString(16)).slice(-2); }).join('');
}

/* Safe to run twice: the SharePoint id stored on the Drive file is checked before anything is created. */
function copyItem_(job, item, parentId, log) {
  return withBackoff_(item.path, log, function () {
    var existing = findBySource_(item.id);
    if (existing) {
      log.push('already in Drive, skipped: ' + item.path);
      return existing;
    }
    var meta = { name: item.name, parents: [parentId], appProperties: { spId: item.id } };
    if (item.type === 'folder') {
      meta.mimeType = FOLDER_MIME;
      return Drive.Files.create(meta, null, { supportsAllDrives: true });
    }
    var blob = fetchSource_(job, item);
    meta.appProperties.md5 = md5_(blob);
    return Drive.Files.create(meta, blob, { supportsAllDrives: true });
  });
}

function share_(fileId, email, role, log) {
  try {
    withBackoff_(email, log, function () {
      return Drive.Permissions.create({ type: 'group', role: role, emailAddress: email }, fileId,
        { supportsAllDrives: true, sendNotificationEmail: false });
    });
  } catch (e) {
    log.push('could not share with ' + email + ': ' + e.message);
  }
}

function setUpFolder_(job, item, parentId, decisions, log) {
  var choice = decisions[item.id];
  var want = intendedAccess(job.inventory, decisions)[item.id];
  var id;
  if (choice === 'own-drive') {
    var existing = findBySource_(item.id);
    if (existing) return existing.id;
    var drive = Drive.Drives.create({ name: job.inventory.site.name + ' - ' + item.name }, 'move-' + item.id);
    id = Drive.Files.create({ name: item.name, parents: [drive.id], mimeType: FOLDER_MIME, appProperties: { spId: item.id } },
      null, { supportsAllDrives: true }).id;
    Object.keys(want).forEach(function (e) { share_(drive.id, e, want[e], log); });
    return id;
  }
  id = copyItem_(job, item, parentId, log).id;
  if (choice === 'limited') Drive.Files.update({ inheritedPermissionsDisabled: true }, id, null, { supportsAllDrives: true });
  var siteAccess = intendedAccess(job.inventory, decisions).site;
  Object.keys(want).forEach(function (e) {
    if (choice === 'limited' ? want[e] !== 'organizer' : !siteAccess[e]) share_(id, e, want[e], log);
  });
  return id;
}

function loadState_() {
  var raw = PropertiesService.getScriptProperties().getProperty('MOVE_STATE');
  return raw ? JSON.parse(raw) : { cursor: 0, ids: {}, problems: {}, driveId: null };
}

function saveState_(state) {
  PropertiesService.getScriptProperties().setProperty('MOVE_STATE', JSON.stringify(state));
}

function runBatch(job, decisions) {
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) throw new Error('Another batch is running');
  try {
    var plan = planPermissions(job.inventory, decisions);
    if (plan.undecided.length) throw new Error('Decide these folders first: ' + plan.undecided.join(', '));
    var started = nowMs_();
    var state = loadState_();
    var log = [];
    if (!state.driveId) {
      state.driveId = Drive.Drives.create({ name: job.inventory.site.name }, 'move-' + job.libraryId).id;
      var siteAccess = intendedAccess(job.inventory, decisions).site;
      Object.keys(siteAccess).forEach(function (e) { share_(state.driveId, e, siteAccess[e], log); });
    }
    var items = job.inventory.items;
    var copied = 0;
    while (state.cursor < items.length && nowMs_() - started < BUDGET_MS) {
      var item = items[state.cursor];
      var parentId = item.parent ? state.ids[item.parent] : state.driveId;
      var ext = item.name.split('.').pop().toLowerCase();
      try {
        if (NO_EQUIVALENT[ext]) {
          state.problems[item.id] = NO_EQUIVALENT[ext];
          log.push('manual: ' + item.path);
        } else if (item.type === 'folder' && item.grants) {
          state.ids[item.id] = setUpFolder_(job, item, parentId, decisions, log);
        } else {
          state.ids[item.id] = copyItem_(job, item, parentId, log).id;
          copied++;
          log.push('done: ' + item.path);
        }
      } catch (e) {
        state.problems[item.id] = e.message;
        log.push('failed: ' + item.path + ' (' + e.message + ')');
      }
      state.cursor++;
      saveState_(state);
    }
    saveState_(state);
    var left = items.length - state.cursor;
    if (left) log.push('time budget reached, checkpoint saved with ' + left + ' items left');
    return { copied: copied, left: left, log: log };
  } finally {
    lock.releaseLock();
  }
}
