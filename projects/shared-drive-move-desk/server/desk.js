'use strict';
const sample = require('./sample');
const { createSandbox } = require('./google');

const TODAY = '2027-01-05';
const MAX_ROWS = 50;
/* Values returned from the script sandbox belong to another realm. */
const plain = (v) => JSON.parse(JSON.stringify(v));
const fail = (status, message) => Object.assign(new Error(message), { status });

function createDesk() {
  let box;
  let decisions;
  let handled;
  let log;
  const job = { libraryId: 'claims-library', inventory: sample.inventory };

  function reset() {
    box = createSandbox(sample);
    decisions = {};
    handled = {};
    log = [];
    return state();
  }

  function state() {
    const plan = plain(box.script.planPermissions(job.inventory, decisions));
    const check = plain(box.script.verifyMove(job, decisions, handled));
    return {
      site: job.inventory.site.name,
      plan: plan.rows,
      undecided: plan.undecided,
      files: job.inventory.items.filter((i) => i.type === 'file').length,
      run: { seen: check.seen, total: check.total, log: log.slice(-40) },
      check,
      handled: Object.entries(handled).map(([id, path]) => ({ id, path })),
    };
  }

  function decide(id, choice) {
    const row = state().plan.find((r) => r.id === id);
    if (!row || !row.choices || !Object.hasOwn(row.choices, choice)) throw fail(422, 'That folder has no such choice');
    if (state().run.seen) throw fail(409, 'The move has started. Press Reset sample data to change the plan.');
    decisions[id] = choice;
    return state();
  }

  function run() {
    const undecided = state().undecided;
    if (undecided.length) throw fail(409, `Decide these folders first: ${undecided.join(', ')}`);
    const result = plain(box.script.runBatch(job, decisions));
    log.push(...(result.log.length ? result.log : ['nothing left to copy']));
    return state();
  }

  function fix(id) {
    const finding = state().check.findings.find((f) => f.id === id);
    if (!finding) throw fail(409, 'That item is not on the cleanup list');
    if (finding.fix === 'recopy') {
      box.script.recopy(job, id);
      log.push(`recopied: ${finding.path}`);
    } else if (finding.fix === 'admin') {
      throw fail(409, 'Create the missing Google group in the admin console, then add it to the drive.');
    } else {
      handled[id] = finding.path;
      log.push(`marked done by hand: ${finding.path}`);
    }
    return state();
  }

  function request(body) {
    if (box.rows.length > MAX_ROWS) box.rows.length = 1;
    const form = {};
    for (const key of ['vendor', 'amount', 'reason', 'neededBy', 'requesterRole']) form[key] = String(body[key] ?? '').slice(0, 120);
    return plain(box.script.submitRequest(form, TODAY));
  }

  function parity() {
    return sample.parityCases.map((c) => {
      const got = plain(box.script.decideRequest(c.input, TODAY));
      const same = Object.entries(c.expect).every(([k, v]) => got[k] === v);
      return { name: c.name, input: c.input, expect: c.expect, got, same };
    });
  }

  reset();
  return { reset, state, decide, run, fix, request, parity };
}

module.exports = { createDesk, TODAY };
