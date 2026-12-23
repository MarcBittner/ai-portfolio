var ROLE_MAP = {
  'Full Control': { role: 'organizer', label: 'Manager' },
  'Edit': { role: 'fileOrganizer', label: 'Content manager' },
  'Contribute': { role: 'writer', label: 'Contributor', note: 'can delete in SharePoint, cannot delete in a shared drive' },
  'Read': { role: 'reader', label: 'Viewer' }
};

var RANK = { reader: 1, writer: 2, fileOrganizer: 3, organizer: 4 };

var FOLDER_CHOICES = {
  'own-drive': 'Move to its own shared drive',
  'limited': 'Limited-access folder',
  'widen': 'Let everyone on the site in'
};

var GUEST_CHOICES = {
  'keep-guest': 'Share this folder with the guest',
  'drop-guest': 'Remove the guest'
};

function accessMap_(grants) {
  var out = {};
  grants.forEach(function (g) {
    var mapped = ROLE_MAP[g.level];
    if (!mapped) throw new Error('No shared drive role for SharePoint level: ' + g.level);
    if (!out[g.email] || RANK[mapped.role] > RANK[out[g.email]]) out[g.email] = mapped.role;
  });
  return out;
}

/* Drive membership is inherited by every folder, so a SharePoint folder that grants less than its site needs a decision. */
function lostRestrictions_(site, folder) {
  var siteAccess = accessMap_(site.grants);
  var folderAccess = accessMap_(folder.grants);
  return Object.keys(siteAccess).filter(function (email) {
    if (siteAccess[email] === 'organizer') return false;
    return !folderAccess[email] || RANK[folderAccess[email]] < RANK[siteAccess[email]];
  });
}

function guests_(site, folder) {
  return folder.grants.filter(function (g) {
    return g.email.split('@')[1] !== site.domain;
  }).map(function (g) { return g.email; });
}

function planPermissions(inventory, decisions) {
  var site = inventory.site;
  var rows = [{
    id: 'site', path: '/', kind: 'drive',
    grants: site.grants.map(describeGrant_), issues: [], choices: null, decision: null
  }];
  inventory.items.filter(function (i) { return i.type === 'folder' && i.grants; }).forEach(function (folder) {
    var lost = lostRestrictions_(site, folder);
    var outside = guests_(site, folder);
    var row = {
      id: folder.id, path: folder.path, kind: 'folder',
      grants: folder.grants.map(describeGrant_), issues: [], choices: null, decision: decisions[folder.id] || null
    };
    if (lost.length) {
      row.issues.push('Fewer people than the site: ' + lost.join(', ') + ' would gain access through drive membership.');
      row.choices = FOLDER_CHOICES;
    } else if (outside.length) {
      row.issues.push('Guest from outside the company: ' + outside.join(', ') + '.');
      row.choices = GUEST_CHOICES;
    }
    rows.push(row);
  });
  var undecided = rows.filter(function (r) { return r.choices && !r.choices[r.decision]; }).map(function (r) { return r.path; });
  return { rows: rows, undecided: undecided };
}

function describeGrant_(g) {
  var m = ROLE_MAP[g.level];
  return { email: g.email, from: g.level, to: m.label, note: m.note || '' };
}

/* Returns the access each permissioned folder should have after the move. */
function intendedAccess(inventory, decisions) {
  var site = inventory.site;
  var out = { site: accessMap_(site.grants) };
  inventory.items.filter(function (i) { return i.type === 'folder' && i.grants; }).forEach(function (folder) {
    var choice = decisions[folder.id];
    var own = accessMap_(folder.grants);
    var managers = {};
    Object.keys(out.site).forEach(function (e) { if (out.site[e] === 'organizer') managers[e] = 'organizer'; });
    var want;
    if (choice === 'own-drive' || choice === 'limited') {
      want = merge_(managers, own);
    } else {
      want = merge_(out.site, own);
      if (choice === 'drop-guest') guests_(site, folder).forEach(function (e) { delete want[e]; });
    }
    out[folder.id] = want;
  });
  return out;
}

function merge_(a, b) {
  var out = {};
  [a, b].forEach(function (m) {
    Object.keys(m).forEach(function (e) {
      if (!out[e] || RANK[m[e]] > RANK[out[e]]) out[e] = m[e];
    });
  });
  return out;
}
