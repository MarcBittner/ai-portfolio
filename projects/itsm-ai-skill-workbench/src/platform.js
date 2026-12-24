'use strict';
// A small stand-in for the ServiceNow server APIs the files in app/ call.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const APP = path.join(__dirname, '..', 'app');
const source = (file) => fs.readFileSync(path.join(APP, file), 'utf8');

function glide(records, roles, acl) {
  return function GlideRecordSecure() {
    let row = null;
    const record = {
      get(field, value) {
        row = records.find((r) => r[field] === value) || null;
        if (!row) return false;
        for (const name of Object.keys(row)) {
          record[name] = { canRead: () => !acl[name] || acl[name].some((role) => roles.includes(role)) };
        }
        return true;
      },
      getValue: (name) => (record[name].canRead() ? row[name] : null),
    };
    return record;
  };
}

function aclRules() {
  const box = {};
  vm.runInNewContext(source('acl/incident.read.js'), box);
  return JSON.parse(JSON.stringify(box.INCIDENT_READ_ACL));
}

function scriptInclude(name, globals) {
  const box = {
    ...globals,
    Class: { create: () => function () { this.initialize.apply(this, arguments); } },
  };
  vm.runInNewContext(source(`script_includes/${name}.js`), box);
  return box[name];
}

const plain = (value) => JSON.parse(JSON.stringify(value));

function buildContext(records, number, roles, options) {
  const Context = scriptInclude('IncidentAiContext', { GlideRecordSecure: glide(records, roles, aclRules()) });
  const built = new Context(options).build(number);
  return built && plain(built);
}

function drafter(options) {
  const Draft = scriptInclude('ResolutionDraft', {});
  return new Draft(options);
}

function runSetPriority(row) {
  const current = { getValue: (f) => row[f], setValue: (f, v) => { row[f] = v; } };
  vm.runInNewContext(source('business_rules/set_priority.js'), { current });
  return row;
}

function runAlertStep(version, number, remote) {
  const outputs = {};
  vm.runInNewContext(source(`flow/create_alert_ticket_${version}.js`), { inputs: { number }, outputs, rest: remote });
  return outputs;
}

module.exports = { source, aclRules, buildContext, drafter, runSetPriority, runAlertStep, APP };
