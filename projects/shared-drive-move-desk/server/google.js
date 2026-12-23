'use strict';
/* In-memory stand-ins for the Apps Script services the .gs files call, so the same code runs here. */
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const SCRIPT_DIR = path.join(__dirname, '..', 'apps-script');
const FILES = ['Permissions.gs', 'Migrate.gs', 'Verify.gs', 'PurchaseRequest.gs', 'Triggers.gs'];
const SECONDS_PER_COPY = 45;

const apiError = (code, message) => Object.assign(new Error(message), { code });
const bytesFor = (id, size) => Buffer.alloc(size, id);
const blob = (buffer) => ({ getBytes: () => buffer });

function createSandbox(sample) {
  const files = new Map();
  const drives = new Map();
  const grants = new Map();
  const props = new Map([['GRAPH_TOKEN', 'sample'], ['DOMAIN', sample.domain], ['REQUEST_SHEET', 'sample-sheet']]);
  const rows = [['Id', 'Date', 'Vendor', 'Amount', 'Reason', 'Needed by', 'Approver', 'Flag', 'Status']];
  const outbox = [];
  const fired = new Set();
  const once = (key) => !fired.has(key) && !!fired.add(key);
  let clock = 0;
  let serial = 0;

  const view = (f) => ({ ...f, size: f.size === undefined ? undefined : String(f.size) });
  const content = (f, data) => {
    if (!data) return;
    const bytes = data.getBytes();
    f.size = bytes.length;
    f.md5Checksum = crypto.createHash('md5').update(Buffer.from(bytes)).digest('hex');
  };

  const Drive = {
    Drives: {
      create(resource, requestId) {
        const found = [...drives.values()].find((d) => d.requestId === requestId);
        if (found) return { id: found.id };
        const id = `drive-${++serial}`;
        drives.set(id, { id, requestId, name: resource.name });
        grants.set(id, new Map());
        return { id };
      },
    },
    Files: {
      create(resource, data) {
        const id = `file-${++serial}`;
        const f = { id, ...resource };
        content(f, data);
        files.set(id, f);
        grants.set(id, new Map());
        clock += SECONDS_PER_COPY * 1000;
        const src = sample.inventory.items.find((i) => i.id === resource.appProperties.spId);
        if (src.lostReply && once(`lost-${src.id}`)) throw apiError(500, 'Drive reply was lost after the file was saved');
        return view(f);
      },
      update(resource, id, data) {
        const f = files.get(id);
        Object.assign(f, resource);
        content(f, data);
        return view(f);
      },
      list({ q }) {
        const spId = /value='([^']+)'/.exec(q)[1];
        return { files: [...files.values()].filter((f) => f.appProperties.spId === spId).map(view) };
      },
    },
    Permissions: {
      create(resource, id) {
        if (sample.missingGroups.includes(resource.emailAddress)) throw apiError(400, 'no Google group with that address');
        grants.get(id).set(resource.emailAddress, resource.role);
        return resource;
      },
      list(id) {
        const chain = [];
        let node = id;
        let limited = false;
        while (node) {
          chain.push({ node, limited });
          const f = files.get(node);
          if (f && f.inheritedPermissionsDisabled) limited = true;
          node = f ? f.parents[0] : null;
        }
        const out = new Map();
        for (const step of chain) {
          for (const [email, role] of grants.get(step.node)) {
            if (step.limited && role !== 'organizer') continue;
            if (!out.has(email)) out.set(email, role);
          }
        }
        return { permissions: [...out].map(([emailAddress, role]) => ({ emailAddress, role })) };
      },
    },
  };

  const UrlFetchApp = {
    fetch(url) {
      const id = /items\/([^/]+)\/content$/.exec(url)[1];
      const src = sample.inventory.items.find((i) => i.id === id);
      const reply = (code, buffer) => ({ getResponseCode: () => code, getBlob: () => blob(buffer) });
      if (src.throttled && once(`429-${id}`)) return reply(429);
      if (src.checkedOut && once(`423-${id}`)) return reply(423);
      const short = src.editedDuringCopy && once(`short-${id}`) ? 512 : 0;
      return reply(200, bytesFor(id, src.size - short));
    },
  };

  const context = vm.createContext({
    console,
    Drive,
    UrlFetchApp,
    PropertiesService: {
      getScriptProperties: () => ({
        getProperty: (k) => (props.has(k) ? props.get(k) : null),
        setProperty: (k, v) => props.set(k, v),
      }),
    },
    LockService: { getScriptLock: () => ({ tryLock: () => true, waitLock: () => {}, releaseLock: () => {} }) },
    Utilities: {
      DigestAlgorithm: { MD5: 'md5' },
      computeDigest: (alg, bytes) => [...crypto.createHash(alg).update(Buffer.from(bytes)).digest()],
      sleep: (ms) => { clock += ms; },
    },
    SpreadsheetApp: {
      openById: () => ({ getSheetByName: () => ({ getLastRow: () => rows.length, appendRow: (r) => rows.push(r) }) }),
    },
    MailApp: { sendEmail: (m) => outbox.push(m) },
  });
  for (const name of FILES) {
    vm.runInContext(fs.readFileSync(path.join(SCRIPT_DIR, name), 'utf8'), context, { filename: name });
  }
  context.nowMs_ = () => clock;
  return { script: context, files, drives, rows, outbox };
}

module.exports = { createSandbox, FILES, SCRIPT_DIR };
