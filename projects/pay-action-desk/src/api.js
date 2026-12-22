import { USERS, issueToken, readToken } from './auth.js';
import { TYPES, impact, periodStart } from './pay.js';
import { seed } from './seed.js';

class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

const SELECT = `SELECT a.id, a.type, a.status, a.old_cents, a.new_cents, to_char(a.effective, 'YYYY-MM-DD') AS effective,
  a.document, a.submitted_by, a.version, m.id AS member_id, m.name AS member_name, m.unit
  FROM actions a JOIN members m ON m.id = a.member_id`;

function view(row, period, user) {
  const type = TYPES[row.type];
  const blockers = {};
  if (row.status === 'draft' || row.status === 'returned') {
    if (user.role !== 'clerk') blockers.submit = 'Only a clerk can submit.';
    else if (!row.document) blockers.submit = `Attach the ${type.document.toLowerCase()} first.`;
  }
  if (row.status === 'submitted') {
    if (user.role !== 'approver') blockers.approve = 'Only an approver can approve or return.';
    else if (row.submitted_by === user.sub) blockers.approve = 'You submitted this action, so another approver has to decide it.';
  }
  return {
    id: row.id,
    type: row.type,
    typeLabel: type.label,
    payItem: type.item,
    requiredDocument: type.document,
    status: row.status,
    member: { id: row.member_id, name: row.member_name, unit: row.unit },
    oldCents: row.old_cents,
    newCents: row.new_cents,
    effective: row.effective,
    document: row.document,
    submittedBy: row.submitted_by,
    version: row.version,
    blockers,
    impact: impact({ oldCents: row.old_cents, newCents: row.new_cents, effective: row.effective }, period),
  };
}

function need(user, role) {
  if (user.role !== role) throw new ApiError(403, `This needs the ${role} role.`);
}

function validDate(value) {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value))
    && new Date(value).toISOString().startsWith(value);
}

function parseChange(body, period) {
  const { memberId, type, newCents, effective } = body;
  if (!Object.hasOwn(TYPES, type)) throw new ApiError(422, 'Choose an action type.');
  if (!Number.isInteger(newCents) || newCents < 0 || newCents > 5_000_000) {
    throw new ApiError(422, 'New monthly amount must be between $0 and $50,000.');
  }
  if (!validDate(effective)) throw new ApiError(422, 'Enter a real effective date.');
  const earliest = `${Number(period.slice(0, 4)) - 1}${period.slice(4)}`;
  if (effective < earliest) throw new ApiError(422, 'Effective date is more than 12 months back.');
  return { memberId: String(memberId), type, newCents, effective };
}

async function currentAmount(q, { memberId, type }) {
  const { rows } = await q(`SELECT ${TYPES[type].column} AS cents FROM members WHERE id = $1`, [memberId]);
  if (!rows.length) throw new ApiError(422, 'Choose a member.');
  return rows[0].cents;
}

export function createHandler({ db, today = () => new Date().toISOString().slice(0, 10) }) {
  const log = (q, id, actor, event) => q('INSERT INTO history (action_id, actor, event) VALUES ($1,$2,$3)', [id, actor, event]);

  async function load(q, id, lock = '') {
    const { rows } = await q(`${SELECT} WHERE a.id = $1 ${lock}`, [id]);
    if (!rows.length) throw new ApiError(404, 'No such action.');
    return rows[0];
  }

  async function transition(user, id, verb, body) {
    const period = periodStart(today());
    return db.tx(async (q) => {
      const row = await load(q, id, 'FOR UPDATE OF a');
      if (body.version !== row.version) throw new ApiError(409, 'Someone else changed this action. It has been reloaded.');
      const open = row.status === 'draft' || row.status === 'returned';
      let status = row.status;
      let { document, submitted_by: submittedBy } = row;
      let event;
      if (verb === 'document') {
        need(user, 'clerk');
        if (!open) throw new ApiError(409, 'Documents can only be added before submission.');
        document = TYPES[row.type].document;
        event = `Attached: ${document}`;
      } else if (verb === 'submit') {
        need(user, 'clerk');
        if (!open) throw new ApiError(409, 'This action was already submitted.');
        if (!document) throw new ApiError(422, view(row, period, user).blockers.submit);
        status = 'submitted';
        submittedBy = user.sub;
        event = 'Submitted for approval';
      } else {
        need(user, 'approver');
        if (row.status !== 'submitted') throw new ApiError(409, 'Only a submitted action can be decided.');
        if (submittedBy === user.sub) throw new ApiError(403, view(row, period, user).blockers.approve);
        if (verb === 'approve') {
          status = 'approved';
          event = 'Approved';
        } else {
          const reason = String(body.reason || '').trim().slice(0, 200);
          if (!reason) throw new ApiError(422, 'Say why it is being returned.');
          status = 'returned';
          event = `Returned: ${reason}`;
        }
      }
      await q('UPDATE actions SET status = $2, document = $3, submitted_by = $4, version = version + 1 WHERE id = $1', [id, status, document, submittedBy]);
      await log(q, id, user.sub, event);
      return view(await load(q, id), period, user);
    });
  }

  async function runPay(user) {
    need(user, 'payroll');
    const period = periodStart(today());
    return db.tx(async (q) => {
      const claim = await q('INSERT INTO pay_runs VALUES ($1,$2,0,0) ON CONFLICT (period) DO NOTHING RETURNING period', [period, user.sub]);
      if (!claim.rows.length) {
        const { rows } = await q('SELECT action_count, total_cents FROM pay_runs WHERE period = $1', [period]);
        return { period, repeated: true, count: rows[0].action_count, totalCents: rows[0].total_cents };
      }
      const { rows } = await q(`${SELECT} WHERE a.status = 'approved' AND a.effective < ($1::date + interval '1 month') ORDER BY a.id FOR UPDATE OF a`, [period]);
      if (!rows.length) throw new ApiError(409, 'Nothing is approved for this pay period yet.');
      let total = 0;
      for (const row of rows) {
        total += view(row, period, user).impact.dueCents;
        await q(`UPDATE members SET ${TYPES[row.type].column} = $2 WHERE id = $1`, [row.member_id, row.new_cents]);
        await q(`UPDATE actions SET status = 'posted', version = version + 1 WHERE id = $1`, [row.id]);
        await log(q, row.id, user.sub, 'Posted to the pay run');
      }
      await q('UPDATE pay_runs SET action_count = $2, total_cents = $3 WHERE period = $1', [period, rows.length, total]);
      return { period, repeated: false, count: rows.length, totalCents: total };
    });
  }

  async function route(method, path, body, user) {
    const period = periodStart(today());
    if (method === 'GET' && path === '/api/actions') {
      const { rows } = await db.query(`${SELECT} ORDER BY a.id`);
      const run = await db.query('SELECT action_count, total_cents FROM pay_runs WHERE period = $1', [period]);
      return {
        period,
        payRun: run.rows[0] ? { count: run.rows[0].action_count, totalCents: run.rows[0].total_cents } : null,
        actions: rows.map((row) => view(row, period, user)),
      };
    }
    if (method === 'GET' && path === '/api/members') {
      const { rows } = await db.query('SELECT id, name, unit, base_cents, housing_cents, special_cents FROM members ORDER BY name');
      return rows.map((m) => ({ id: m.id, name: m.name, unit: m.unit, current: { promotion: m.base_cents, housing: m.housing_cents, special: m.special_cents } }));
    }
    if (method === 'POST' && path === '/api/preview') {
      const change = parseChange(body, period);
      const oldCents = await currentAmount(db.query, change);
      return { oldCents, ...impact({ oldCents, newCents: change.newCents, effective: change.effective }, period) };
    }
    if (method === 'POST' && path === '/api/actions') {
      need(user, 'clerk');
      const change = parseChange(body, period);
      return db.tx(async (q) => {
        const oldCents = await currentAmount(q, change);
        if (oldCents === change.newCents) throw new ApiError(422, 'The new amount is the same as the current one.');
        const { rows } = await q(`SELECT coalesce(max(substring(id from 4)::int), 1000) + 1 AS n FROM actions`);
        const id = `PA-${rows[0].n}`;
        const inserted = await q(
          `INSERT INTO actions (id, member_id, type, status, old_cents, new_cents, effective) VALUES ($1,$2,$3,'draft',$4,$5,$6)
           ON CONFLICT DO NOTHING RETURNING id`,
          [id, change.memberId, change.type, oldCents, change.newCents, change.effective],
        );
        if (!inserted.rows.length) throw new ApiError(409, 'This member already has an open action for that pay item.');
        await log(q, id, user.sub, 'Created');
        return view(await load(q, id), period, user);
      });
    }
    if (method === 'POST' && path === '/api/pay-run') return runPay(user);
    const match = /^\/api\/actions\/(PA-\d+)(?:\/(document|submit|approve|return|history))?$/.exec(path);
    if (match) {
      const [, id, verb] = match;
      if (method === 'GET' && verb === 'history') {
        const { rows } = await db.query('SELECT actor, event, at FROM history WHERE action_id = $1 ORDER BY seq', [id]);
        return rows;
      }
      if (method === 'POST' && verb && verb !== 'history') return transition(user, id, verb, body);
    }
    throw new ApiError(404, 'Not found.');
  }

  const reply = (statusCode, payload) => ({
    statusCode,
    headers: { 'content-type': 'application/json', 'cache-control': 'no-store' },
    body: JSON.stringify(payload),
  });

  // Takes an API Gateway HTTP API (payload 2.0) event, so it runs under Lambda or the local server.
  return async function handler(event) {
    try {
      const method = event.requestContext.http.method;
      const path = event.rawPath;
      let body = {};
      if (event.body) {
        try {
          body = JSON.parse(event.body) ?? {};
        } catch {
          throw new ApiError(400, 'Body is not valid JSON.');
        }
      }
      if (method === 'POST' && path === '/api/session') {
        if (!Object.hasOwn(USERS, body.role)) throw new ApiError(422, 'Unknown role.');
        return reply(200, { token: issueToken(USERS[body.role]), name: USERS[body.role].name, role: body.role });
      }
      const user = readToken(event.headers?.authorization);
      if (!user) throw new ApiError(401, 'Sign in again.');
      if (method === 'POST' && path === '/api/reset') {
        await seed(db, today());
        return reply(200, { ok: true });
      }
      return reply(200, await route(method, path, body, user));
    } catch (error) {
      if (error instanceof ApiError) return reply(error.status, { error: error.message });
      console.error(error);
      return reply(500, { error: 'Something went wrong on the server.' });
    }
  };
}
