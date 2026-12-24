// A small stand-in for the server side of the platform. Rule scripts run here, in V8, with no network and no files.
// It has its own reading of encoded queries on purpose: it checks the predictor, so it must not share its code.
globalThis.__matches = null;
globalThis.__run = (function () {
  "use strict";
  let W, out, stack, depth, writes, asyncQueue, serial;
  const MAX_DEPTH = 12, MAX_WRITES = 2000;
  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  const norm = (v) => (v === null || v === undefined ? "" : String(v));

  // --- encoded queries
  const OPS = ["NOT LIKE", "NOT IN", "ISNOTEMPTY", "ISEMPTY", "STARTSWITH", "ENDSWITH", "CHANGESFROM", "CHANGESTO",
    "VALCHANGES", "CHANGES", "ANYTHING", "LIKE", "IN", "!=", "<=", ">=", "=", "<", ">"];
  function splitTerm(term) {
    const field = /^[a-z0-9_.]+/.exec(term);
    if (field) {
      const rest = term.slice(field[0].length);
      const op = OPS.find((o) => rest.startsWith(o));
      if (op && !rest.startsWith("INSTANCEOF")) return { field: field[0], op, value: rest.slice(op.length) };
    }
    throw new Error("Query operator not supported in the sandbox: " + term);
  }
  function matches(query, now, before, user, insert, table) {
    const groups = norm(query).split("^NQ");
    return groups.some((group) => {
      const terms = [];
      for (const raw of group.replace(/\^\^/g, "\u0000").split("^")) {
        const t = raw.replace(/\u0000/g, "^");
        if (t === "" || t === "EQ" || /^(ORDERBY|GROUPBY|TRENDBY)/.test(t)) continue;
        if (t.startsWith("OR") && terms.length) terms[terms.length - 1].push(splitTerm(t.slice(2)));
        else terms.push([splitTerm(t.startsWith("OR") ? t.slice(2) : t)]);
      }
      return terms.every((any) => any.some((c) => holds(c, now, before, user, insert, table)));
    });
  }
  function holds(c, now, before, user, insert, table) {
    let want = c.value;
    if (/^javascript:/.test(want)) {
      if (!/^javascript:gs\.getUserID\(\);?$/.test(want)) throw new Error("Scripted value not supported: " + want);
      want = user;
    }
    const have = walkTo(now, table, c.field), was = insert ? "" : before ? norm(before[c.field]) : null;
    switch (c.op) {
      case "ANYTHING": return true;
      case "ISEMPTY": return have === "";
      case "ISNOTEMPTY": return have !== "";
      case "=": return have === want;
      case "!=": return have !== want;
      case "IN": return want.split(",").includes(have);
      case "NOT IN": return !want.split(",").includes(have);
      case "LIKE": return have.toLowerCase().includes(want.toLowerCase());
      case "NOT LIKE": return !have.toLowerCase().includes(want.toLowerCase());
      case "STARTSWITH": return have.toLowerCase().startsWith(want.toLowerCase());
      case "ENDSWITH": return have.toLowerCase().endsWith(want.toLowerCase());
      case "CHANGES": case "VALCHANGES": return was !== null && was !== have;
      case "CHANGESTO": return was !== null && was !== have && have === want;
      case "CHANGESFROM": return was !== null && was !== have && was === want;
    }
    if (have === "") return false;
    const num = have.trim() !== "" && want.trim() !== "" && !isNaN(have) && !isNaN(want);
    const a = num ? Number(have) : have, b = num ? Number(want) : want;
    return c.op === "<" ? a < b : c.op === ">" ? a > b : c.op === "<=" ? a <= b : a >= b;
  }
  function walkTo(row, table, path) {
    const parts = path.split(".");
    for (let i = 0; i < parts.length - 1; i++) {
      const next = referenceTable(table, parts[i]);
      row = next && findRow(next, norm(row[parts[i]]));
      if (!row) return "";
      table = next;
    }
    return norm(row[parts[parts.length - 1]]);
  }

  // --- tables
  function lineage(table) {
    const l = [table];
    while (W && W.parents[l[l.length - 1]] && l.length < 20) l.push(W.parents[l[l.length - 1]]);
    return l;
  }
  function referenceTable(table, field) {
    if (!W) return "";
    for (const t of lineage(table)) if (W.references[t + "." + field]) return W.references[t + "." + field];
    return "";
  }
  function spread(table) { return Object.keys(W.tables).filter((t) => lineage(t).includes(table)); }
  function rowsOf(table) {
    const all = [];
    for (const t of spread(table)) for (const r of Object.values(W.tables[t])) all.push([t, r]);
    return all;
  }
  function findRow(table, id) {
    for (const t of spread(table)) if (own(W.tables[t], id)) return W.tables[t][id];
    return null;
  }

  // --- what scripts see
  function element(rec, table, row, field) {
    const get = () => norm(row()[field]);
    const m = {
      toString: get, valueOf: get, getValue: get, getDisplayValue: get, getName: () => field,
      nil: () => get() === "", hasValue: () => get() !== "",
      changes: () => rec.__changed(field), changesTo: (v) => rec.__changed(field) && get() === norm(v),
      changesFrom: (v) => rec.__changed(field) && rec.__was(field) === norm(v),
      getReferenceTable: () => referenceTable(table, field),
      getRefRecord: () => { const g = new GlideRecord(referenceTable(table, field)); g.get(get()); return g; },
    };
    return new Proxy(m, {
      get(_, p) {
        if (p === Symbol.toPrimitive) return get;
        if (typeof p === "symbol") return undefined;
        if (own(m, p)) return m[p];
        if (p === "length") return get().length;
        const next = referenceTable(table, field);
        if (!next) return typeof ""[p] === "function" ? (...a) => get()[p](...a) : undefined;
        const other = findRow(next, get()) || {};
        return element({ __changed: () => false, __was: () => "" }, next, () => other, p);
      },
    });
  }
  function wrap(rec) {
    return new Proxy(rec, {
      get(t, p) {
        if (typeof p === "symbol" || p in t) return t[p];
        return element(t, t.__table, () => t.__row || {}, p);
      },
      set(t, p, v) {
        if (typeof p === "string" && p.startsWith("__")) t[p] = v;
        else { t.__row = t.__row || {}; t.__row[p] = norm(v); }
        return true;
      },
    });
  }
  class Rec {
    constructor(table) {
      this.__table = table; this.__row = {}; this.__old = null; this.__terms = []; this.__list = null; this.__at = -1;
      this.__quiet = false; this.__op = ""; this.__limit = Infinity; this.__placed = false;
    }
    __changed(f) { return norm(this.__row[f]) !== this.__was(f); }
    __was(f) { return this.__old ? norm(this.__old[f]) : ""; }
    addQuery(field, op, value) {
      if (arguments.length === 1) return this.addEncodedQuery(field);
      if (arguments.length === 2) { value = op; op = "="; }
      op = String(op).toUpperCase(); op = op === "CONTAINS" ? "LIKE" : op === "DOES NOT CONTAIN" ? "NOT LIKE" : op;
      const any = [String(field) + op + norm(value).replace(/\^/g, "^^")];
      this.__terms.push(any);
      const link = { addOrCondition(f, o, v) {
        if (arguments.length === 2) { v = o; o = "="; }
        any.push(String(f) + String(o).toUpperCase() + norm(v).replace(/\^/g, "^^")); return link;
      } };
      return link;
    }
    addEncodedQuery(q) { this.__terms.push([String(q)]); }
    addActiveQuery() { return this.addQuery("active", "true"); }
    addNullQuery(f) { this.__terms.push([f + "ISEMPTY"]); }
    addNotNullQuery(f) { this.__terms.push([f + "ISNOTEMPTY"]); }
    orderBy() {} orderByDesc() {} autoSysFields() {}
    setLimit(n) { this.__limit = Number(n); }
    __select() {
      return rowsOf(this.__table).filter(([t, r]) => this.__terms.every((any) =>
        any.some((q) => matches(q, r, null, W.user, false, t)))).slice(0, this.__limit);
    }
    query() { this.__list = this.__select(); this.__at = -1; this.__placed = false; }
    _query() { this.query(); }
    hasNext() { return !!this.__list && this.__at + 1 < this.__list.length; }
    next() {
      if (!this.hasNext()) { this.__placed = false; return false; }
      const [t, r] = this.__list[++this.__at];
      return this.__load(t, r);
    }
    _next() { return this.next(); }
    __load(t, r) {
      const live = W.tables[t][r.sys_id];
      this.__real = t; this.__row = Object.assign({}, live || r); this.__old = Object.assign({}, live || r);
      this.__placed = true;
      return true;
    }
    get(a, b) {
      const q = arguments.length > 1 ? [[a + "=" + norm(b)]] : [["sys_id=" + norm(a)]];
      const g = new Rec(this.__table); g.__terms = q;
      const found = g.__select()[0];
      this.__placed = false;
      return found ? this.__load(found[0], found[1]) : false;
    }
    getRowCount() { return this.__list ? this.__list.length : 0; }
    getValue(f) { const v = norm(this.__row[f]); return v === "" ? null : v; }
    getDisplayValue(f) { return f ? norm(this.__row[f]) : norm(this.__row.number); }
    getElement(f) { return element(this, this.__table, () => this.__row, f); }
    setValue(f, v) { this.__row[f] = norm(v); }
    getUniqueValue() { return norm(this.__row.sys_id); }
    getTableName() { return this.__table; }
    getRecordClassName() { return this.__real || this.__table; }
    isValidRecord() { return this.__placed; }
    isValid() { return own(W.tables, this.__table); }
    initialize() { this.__row = {}; this.__old = null; this.__placed = false; }
    newRecord() { this.initialize(); }
    setWorkflow(on) { this.__quiet = on === false; }
    operation() { return this.__op; }
    isNewRecord() { return this.__op === "insert"; }
    setAbortAction(on) { if (on === true) this.__abort = true; }
    insert() {
      const row = Object.assign({}, this.__row); delete row.sys_id;
      return save(this.__table, "insert", row, null, this.__quiet);
    }
    update() {
      const id = this.__row.sys_id, table = this.__real || this.__table;
      const old = id && W.tables[table] && W.tables[table][id];
      if (!old) return null;
      const row = Object.assign({}, old);
      let differs = false;
      // Only what this script set is written; what others wrote in the meantime stays.
      for (const f of Object.keys(this.__row)) {
        if (this.__old && norm(this.__row[f]) === norm(this.__old[f])) continue;
        if (norm(row[f]) !== norm(this.__row[f])) { row[f] = norm(this.__row[f]); differs = true; }
      }
      return differs ? save(table, "update", row, old, this.__quiet) : id;
    }
    deleteRecord() {
      const table = this.__real || this.__table, old = W.tables[table] && W.tables[table][this.__row.sys_id];
      return old ? !!save(table, "delete", Object.assign({}, old), old, this.__quiet) : false;
    }
    updateMultiple() {
      const sets = this.__row;
      for (const [t, r] of this.__select()) {
        const g = new Rec(t); g.__load(t, r); g.__quiet = this.__quiet; Object.assign(g.__row, sets); g.update();
      }
    }
    deleteMultiple() {
      for (const [t, r] of this.__select()) {
        const g = new Rec(t); g.__load(t, r); g.__quiet = this.__quiet; g.deleteRecord();
      }
    }
  }
  function GlideRecord(table) { return wrap(new Rec(String(table))); }

  // --- one write
  function effect(kind, table, row, name, extra) {
    out.effects.push(Object.assign({ kind, table, sys_id: norm(row && row.sys_id), number: norm(row && (row.number || row.name)),
      name: name || "", rule: stack[stack.length - 1] || "", stack: stack.slice() }, extra || {}));
  }
  const fits = (r, table, op) => r.ops.includes(op) && (lineage(table).includes(r.table) || r.table === "global");

  function save(table, op, row, old, quiet) {
    if (!own(W.tables, table)) throw new Error("No table " + table + " in the sandbox");
    if (++writes > MAX_WRITES) throw new Error("Stopped after " + MAX_WRITES + " writes");
    if (depth >= MAX_DEPTH) { out.errors.push({ rule: stack[stack.length - 1] || "", message: "Loop stopped: rules keep saving " + table + " again" }); return null; }
    depth++;
    try {
      if (op === "insert") { row.sys_id = "new" + String(++serial).padStart(5, "0") + W.seed; row.sys_class_name = table; row.sys_mod_count = "0"; }
      const rules = quiet ? [] : W.rules.filter((r) => fits(r, table, op));
      const rec = new Rec(table);
      rec.__row = row; rec.__old = old && Object.assign({}, old); rec.__op = op; rec.__real = table; rec.__placed = true;
      const current = wrap(rec), previous = old ? wrap(Object.assign(new Rec(table), { __row: Object.assign({}, old) })) : null;
      for (const r of rules) if (r.when === "before") {
        const start = Object.assign({}, rec.__row);
        run(r, current, previous, rec, op);
        for (const f of Object.keys(rec.__row)) if (norm(start[f]) !== norm(rec.__row[f]) && !rec.__abort) {
          stack.push(r.name); effect("field", table, row, f, { value: norm(rec.__row[f]) }); stack.pop();
        }
        if (rec.__abort) {
          stack.push(r.name); effect("abort", table, old || row, r.name, { message: rec.__message || out.messages[out.messages.length - 1] || "" }); stack.pop();
          return null;
        }
      }
      const broken = op === "delete" ? null : policy(table, rec.__row, old, op);
      if (broken) { effect("abort", table, old || row, broken.name, { message: broken.message }); return null; }
      if (op === "delete") delete W.tables[table][row.sys_id];
      else {
        if (op === "update") rec.__row.sys_mod_count = String(Number(norm(old.sys_mod_count) || 0) + 1);
        rec.__row.sys_updated_on = W.now;
        W.tables[table][row.sys_id] = Object.assign({}, rec.__row);
      }
      out.changes.push({ op, table, sys_id: row.sys_id });
      if (depth > 1) effect(op, table, rec.__row);
      const saved = Object.assign({}, rec.__row);
      for (const r of rules) if (r.when === "after") run(r, current, previous, rec, op);
      for (const r of rules) if (r.when !== "after" && r.when !== "before" &&
        matches(r.query, saved, old, W.user, op === "insert", table)) asyncQueue.push([r, table, saved, op, stack.slice()]);
      if (!quiet) for (const n of W.notifications) if (n.ops.includes(op) && lineage(table).includes(n.table) &&
        matches(n.query, saved, old, W.user, op === "insert", table)) mail(n, table, saved, []);
      return row.sys_id;
    } finally { depth--; }
  }

  function policy(table, row, old, op) {
    for (const p of W.policies) {
      if (!(p.table === table || (p.inherit && lineage(table).includes(p.table)))) continue;
      if (!matches(p.query, row, old, W.user, op === "insert", table)) continue;
      const empty = p.fields.filter(([f, what]) => what === "mandatory" && norm(row[f]) === "").map(([f]) => f);
      const locked = p.fields.filter(([f, what]) => what === "read-only" && norm(row[f]) !== norm(old && old[f])).map(([f]) => f);
      if (empty.length) return { name: p.name, message: "Data Policy Exception: these fields are mandatory: " + empty.join(", ") };
      if (locked.length) return { name: p.name, message: "Data Policy Exception: these fields are read only: " + locked.join(", ") };
    }
    return null;
  }

  function run(rule, current, previous, rec, op) {
    stack.push(rule.name);
    try {
      if (!matches(rule.query, rec.__row, rec.__old, W.user, op === "insert", rec.__table)) return;
      if (rule.condition) {
        globalThis.current = current; globalThis.previous = previous; globalThis.answer = undefined;
        const last = (0, eval)(rule.condition);
        const answer = globalThis.answer === undefined ? last : globalThis.answer;
        delete globalThis.current; delete globalThis.previous; delete globalThis.answer;
        if (!answer) return;
      }
      if (rule.when === "before") {
        for (const [f, v] of rule.template) rec.__row[f] = v;
        if (rule.aborts) rec.__abort = true;
      }
      if (rule.script) (0, eval)("(function (current, previous) {" + rule.script + "\n})")(current, previous);
    } catch (e) {
      if (/^Stopped after/.test(e && e.message)) throw e;
      out.errors.push({ rule: rule.name, message: String((e && e.message) || e).slice(0, 300) });
    } finally { stack.pop(); }
  }

  function mail(n, table, row, parms) {
    let to = [];
    for (const f of n.recipient_fields) to.push(...norm(row[f]).split(","));
    if (n.parm1) to.push(...norm(parms[0]).split(","));
    if (n.parm2) to.push(...norm(parms[1]).split(","));
    to.push(...n.users);
    for (const g of n.groups) for (const m of Object.values(W.tables.sys_user_grmember || {})) if (m.group === g) to.push(m.user);
    to = [...new Set(to.map((t) => t.trim()).filter(Boolean))].sort();
    effect("email", table, row, n.name, { people: to, subject: n.subject.replace(/\$\{(\w+)\}/g, (_, f) => norm(row[f])) });
  }

  // --- the platform names scripts use
  class DateTime {
    constructor(v) { this.v = v ? String(v) : W.now; }
    getDisplayValue() { return this.v; } getValue() { return this.v; } toString() { return this.v; }
    getNumericValue() { return Date.parse(this.v.replace(" ", "T") + "Z"); }
  }
  function outgoing(kind) {
    return function (...names) {
      const name = names.filter((n) => typeof n === "string").join(" ") || kind;
      const reply = { getStatusCode: () => 200, getBody: () => "", haveError: () => false, getErrorMessage: () => "", getHeader: () => "" };
      const send = () => { effect("rest", "", null, name); return reply; };
      return new Proxy({}, { get: (_, p) => (["execute", "executeAsync", "get", "post", "put", "del"].includes(p) ? send : () => undefined) });
    };
  }
  const gs = {
    info() {}, log() {}, warn() {}, error() {}, debug() {}, print() {},
    addInfoMessage() {}, addErrorMessage(m) { out.messages.push(norm(m)); },
    getMessage: norm, getProperty: (_, d) => norm(d), getUserID: () => W.user, getUserName: () => W.user,
    hasRole: (r) => W.roles.includes(String(r)) || W.roles.includes("admin"), isInteractive: () => false,
    nil: (v) => v === null || v === undefined || String(v) === "",
    now: () => W.now.slice(0, 10), nowDateTime: () => W.now, generateGUID: () => "guid" + ++serial,
    eventQueue(name, rec, p1, p2) {
      const row = rec ? Object.assign({}, rec.__row) : {}, table = rec ? rec.__real || rec.__table : "";
      for (const n of W.notifications) if (n.event === String(name) && matches(n.query, row, null, W.user, false, table))
        mail(n, table, row, [norm(p1), norm(p2)]);
    },
  };
  function install(name, value) { Object.defineProperty(globalThis, name, { value, configurable: true, writable: true }); }

  globalThis.__matches = (query, row, user) => { W = null; return matches(query, row, null, user, false, ""); };

  return function (world, write) {
    W = world; out = { effects: [], changes: [], errors: [], messages: [] };
    stack = []; depth = 0; writes = 0; asyncQueue = []; serial = 0;
    install("gs", gs); install("GlideRecord", GlideRecord); install("GlideRecordSecure", GlideRecord);
    install("GlideDateTime", DateTime);
    install("Class", { create: () => function (...a) { if (this.initialize) this.initialize(...a); } });
    if (!Object.extendsObject) Object.defineProperty(Object, "extendsObject", { value: (base, more) =>
      Object.assign(Object.create(base.prototype), more) });
    install("sn_ws", { RESTMessageV2: outgoing("RESTMessageV2"), SOAPMessageV2: outgoing("SOAPMessageV2") });
    for (const [name, code] of Object.entries(W.includes)) {
      if (!/^[A-Za-z_$][\w$]*$/.test(name) || own(globalThis, name)) continue;
      Object.defineProperty(globalThis, name, { configurable: true, get() {
        delete globalThis[name]; (0, eval)(code); return globalThis[name];
      } });
    }
    let id = null, fatal = "";
    try {
      const old = write.sys_id ? W.tables[write.table][write.sys_id] : null;
      const row = Object.assign({}, old || {}, write.values);
      const same = old && write.op === "update" && Object.keys(write.values).every((f) => norm(old[f]) === norm(write.values[f]));
      id = same ? write.sys_id : save(write.table, write.op, row, old, false);
      while (asyncQueue.length) {
        const [r, table, row, op, from] = asyncQueue.shift();
        const rec = new Rec(table);
        rec.__row = Object.assign({}, row); rec.__old = Object.assign({}, row); rec.__op = op; rec.__real = table;
        stack = from; run(Object.assign({}, r, { query: "" }), wrap(rec), null, rec, op); stack = [];
      }
    } catch (e) { fatal = String((e && e.message) || e).slice(0, 300); }
    const rows = {};
    for (const c of out.changes) if (c.op !== "delete" && W.tables[c.table][c.sys_id]) rows[c.table + "/" + c.sys_id] = W.tables[c.table][c.sys_id];
    return JSON.stringify({ sys_id: id, fatal, effects: out.effects, changes: out.changes, errors: out.errors, messages: out.messages, rows });
  };
})();
