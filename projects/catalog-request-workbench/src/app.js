import { readFileSync } from 'node:fs';
import { apis, createDb, insertRow, rows, run } from './platform.js';

const source = (path) => readFileSync(new URL(`../app/${path}`, import.meta.url), 'utf8');

export const RELEASES = ['1.0', '1.1'];
const includePath = (release) => `script_includes/AccessRules.v${release.replace('.', '_')}.js`;

export const SCRIPTS = [
  { path: 'client_scripts/on_change_level.js', kind: 'client_script', name: 'Client Script: show admin reason (onChange)' },
  { path: 'client_scripts/on_submit_dates.js', kind: 'client_script', name: 'Client Script: check dates (onSubmit)' },
  { path: 'script_includes/AccessRules.v1_0.js', kind: 'script_include', name: 'Script Include: AccessRules, release 1.0' },
  { path: 'script_includes/AccessRules.v1_1.js', kind: 'script_include', name: 'Script Include: AccessRules, release 1.1' },
  { path: 'business_rules/validate_request.js', kind: 'business_rule', name: 'Business Rule: validate request (before insert)' },
  { path: 'business_rules/start_approvals.js', kind: 'business_rule', name: 'Business Rule: start approvals (after insert)' },
  { path: 'business_rules/advance_approval.js', kind: 'business_rule', name: 'Business Rule: advance approval (after update)' },
  { path: 'acls/request_read.js', kind: 'acl', name: 'ACL: read request' },
  { path: 'acls/approval_write.js', kind: 'acl', name: 'ACL: decide approval' },
  { path: 'workflow/provision_access.js', kind: 'workflow', name: 'Workflow activity: provision access' },
  { path: 'reports/open_by_system.fixed.js', kind: 'report', name: 'Report: open requests by system' },
].map((s) => ({ ...s, code: source(s.path) }));

export const USERS = [
  { sys_id: 'dana', name: 'Dana Reyes', title: 'Federal analyst', manager: 'marcus', role: '', contract_end: '' },
  { sys_id: 'priya', name: 'Priya Shah', title: 'Contractor', manager: 'marcus', role: '', contract_end: isoIn(60) },
  { sys_id: 'marcus', name: 'Marcus Lee', title: 'Supervisor', manager: 'jordan', role: '', contract_end: '' },
  { sys_id: 'elena', name: 'Elena Ortiz', title: 'System owner', manager: 'jordan', role: '', contract_end: '' },
  { sys_id: 'sam', name: 'Sam Whitfield', title: 'Security officer', manager: 'jordan', role: 'security_officer', contract_end: '' },
  { sys_id: 'jordan', name: 'Jordan Kim', title: 'Service desk (itil)', manager: '', role: 'itil', contract_end: '' },
];

export const SYSTEMS = [
  { sys_id: 'cases', name: 'Case Records', owner: 'elena' },
  { sys_id: 'grants', name: 'Grants Reporting', owner: 'elena' },
  { sys_id: 'travel', name: 'Travel Booking', owner: 'elena' },
];

export function isoIn(days) {
  return new Date(Date.now() + days * 86400000).toISOString().slice(0, 10);
}

export function createInstance(release = '1.0') {
  const db = createDb();
  USERS.forEach((u) => insertRow(db, 'sys_user', u));
  SYSTEMS.forEach((s) => insertRow(db, 'u_mission_system', s));
  const state = { db, release, userId: 'dana', identityDown: false, number: 1000, trace: [], messages: [], calls: [] };

  const gs = {
    getUserID: () => state.userId,
    hasRole: (role) => USERS.find((u) => u.sys_id === state.userId)?.role === role,
    addErrorMessage: (m) => state.messages.push(m),
  };
  const sn_ws = {
    RESTMessageV2: class {
      constructor() { this.params = {}; }
      setStringParameterNoEscape(k, v) { this.params[k] = v; }
      execute() {
        const status = state.identityDown ? 503 : 201;
        state.calls.push({ ...this.params, status });
        return { getStatusCode: () => status };
      }
    },
  };

  const hooks = {
    before(table, operation, current) {
      if (table === 'sc_req_item' && operation === 'insert') {
        exec('business_rules/validate_request.js', { current, previous: null });
        return !current.meta.abort;
      }
      return true;
    },
    after(table, operation, current, previous) {
      if (table === 'sc_req_item' && operation === 'insert') {
        exec('business_rules/start_approvals.js', { current, previous: null });
      } else if (table === 'sysapproval_approver' && operation === 'update' && previous.state === 'requested' && current.state !== 'requested') {
        exec('business_rules/advance_approval.js', { current, previous });
      } else if (table === 'sc_req_item' && operation === 'update' && current.state === 'fulfilling' && previous.state !== 'fulfilling') {
        exec('workflow/provision_access.js', { current });
      }
    },
  };

  const platform = apis(db, hooks);
  const include = source(includePath(release));
  const nameOf = (path) => SCRIPTS.find((s) => s.path === path).name;

  function exec(path, context) {
    state.trace.push(nameOf(path));
    const AccessRules = run(`${include}\n;`, includePath(release), platform).AccessRules;
    return run(source(path), path, { ...platform, AccessRules, gs, sn_ws, ...context });
  }

  const can = (acl, current) => Boolean(exec(acl, { current, answer: false }).answer);
  const record = (table, id) => {
    const gr = new platform.GlideRecord(table);
    return gr.get(id) ? gr : null;
  };

  function begin(userId) {
    state.userId = userId;
    state.trace = [];
    state.messages = [];
  }

  return {
    state,
    submit(userId, form) {
      begin(userId);
      const gr = new platform.GlideRecord('sc_req_item');
      gr.number = `RITM${++state.number}`;
      gr.requested_for = userId;
      gr.system = form.system;
      gr.access_level = form.access_level;
      gr.justification = form.justification;
      gr.admin_reason = form.admin_reason ?? '';
      gr.end_date = form.end_date;
      gr.state = 'awaiting_approval';
      return { ok: Boolean(gr.insert()), number: gr.number };
    },
    decide(userId, approvalId, decision) {
      begin(userId);
      const approval = record('sysapproval_approver', approvalId);
      if (!approval) return { ok: false };
      if (!can('acls/approval_write.js', approval)) {
        state.messages.push('Refused by the access rule: only the named approver can decide, at their turn, and never on their own request.');
        return { ok: false };
      }
      approval.state = decision;
      approval.update();
      return { ok: true };
    },
    retry(userId, requestId) {
      begin(userId);
      const request = record('sc_req_item', requestId);
      if (!request || request.state !== 'fulfilment_failed' || !gs.hasRole('itil')) {
        state.messages.push('Only the service desk can retry a failed request.');
        return { ok: false };
      }
      request.state = 'fulfilling';
      request.update();
      return { ok: request.state === 'closed_complete' };
    },
    view(userId) {
      const trace = state.trace;
      state.trace = [];
      const previous = state.userId;
      state.userId = userId;
      const approvals = rows(db, 'sysapproval_approver');
      const visible = rows(db, 'sc_req_item').filter((r) => can('acls/request_read.js', record('sc_req_item', r.sys_id)));
      state.trace = trace;
      state.userId = previous;
      return {
        release,
        identityDown: state.identityDown,
        requests: visible.map((r) => ({ ...r, approvals: approvals.filter((a) => a.request === r.sys_id) })),
        grants: rows(db, 'u_access_grant'),
        incidents: rows(db, 'incident'),
        calls: state.calls,
        trace,
        messages: state.messages,
      };
    },
  };
}

const CASES = [
  { name: 'A short justification is refused', user: 'dana', form: { justification: 'need it' }, expect: 'refused' },
  { name: 'A standard request goes to the supervisor, then the system owner', user: 'dana', form: {}, expect: 'approvers:marcus,elena' },
  { name: 'NEW: privileged access also needs the security officer', user: 'dana', form: { access_level: 'privileged' }, expect: 'approvers:marcus,elena,sam' },
  { name: 'NEW: a contractor cannot hold access past the contract end', user: 'priya', form: { end_date: isoIn(200) }, expect: 'refused' },
  { name: 'A requester cannot approve their own request', user: 'marcus', form: {}, expect: 'self-refused' },
  { name: 'A retry after an outage creates one entitlement', user: 'dana', form: {}, expect: 'one-grant' },
];

function outcome(release, test) {
  const app = createInstance(release);
  const sent = app.submit(test.user, {
    system: 'cases', access_level: 'standard', end_date: isoIn(30),
    justification: 'Assigned to the quarterly case review team.', ...test.form,
  });
  if (!sent.ok) return 'refused';
  const chain = () => rows(app.state.db, 'sysapproval_approver');
  const approveAll = () => {
    for (let i = 0; i < chain().length; i++) app.decide(chain()[i].approver, chain()[i].sys_id, 'approved');
  };
  if (test.expect === 'self-refused') {
    const [first] = chain();
    app.state.db.tables.get('sysapproval_approver').get(first.sys_id).approver = test.user;
    return app.decide(test.user, first.sys_id, 'approved').ok ? 'self-approved' : 'self-refused';
  }
  if (test.expect === 'one-grant') {
    app.state.identityDown = true;
    approveAll();
    app.state.identityDown = false;
    const [request] = rows(app.state.db, 'sc_req_item');
    app.retry('jordan', request.sys_id);
    app.retry('jordan', request.sys_id);
    return rows(app.state.db, 'u_access_grant').length === 1 ? 'one-grant' : 'wrong grant count';
  }
  return `approvers:${chain().map((a) => a.approver).join(',')}`;
}

export function acceptance() {
  return CASES.map((test) => ({
    name: test.name,
    results: Object.fromEntries(RELEASES.map((r) => [r, outcome(r, test) === test.expect])),
  }));
}

export function performance(size) {
  const db = createDb();
  SYSTEMS.forEach((s) => insertRow(db, 'u_mission_system', s));
  for (let i = 0; i < size; i++) {
    insertRow(db, 'sc_req_item', {
      system: SYSTEMS[i % 3].sys_id,
      state: i % 4 === 0 ? 'closed_complete' : 'awaiting_approval',
    });
  }
  const platform = apis(db);
  return ['slow', 'fixed'].map((variant) => {
    const code = source(`reports/open_by_system.${variant}.js`);
    db.queries = 0;
    db.rowsRead = 0;
    const started = process.hrtime.bigint();
    const { result } = run(code, variant, { ...platform, result: null });
    const ms = Number(process.hrtime.bigint() - started) / 1e6;
    return { variant, code, queries: db.queries, rowsRead: db.rowsRead, ms: Math.round(ms * 10) / 10, result: { ...result } };
  });
}
