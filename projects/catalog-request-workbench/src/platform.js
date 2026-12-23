// A small in-memory stand-in for the ServiceNow server APIs the scripts in app/ call.
import vm from 'node:vm';

export function createDb() {
  return { tables: new Map(), seq: 0, queries: 0, rowsRead: 0 };
}

export function insertRow(db, table, row) {
  const sys_id = row.sys_id ?? `${table}_${++db.seq}`;
  if (!db.tables.has(table)) db.tables.set(table, new Map());
  db.tables.get(table).set(sys_id, { ...row, sys_id });
  return sys_id;
}

export const rows = (db, table) => [...(db.tables.get(table)?.values() ?? [])];

function matches(row, [field, op, value]) {
  const actual = String(row[field] ?? '');
  if (op === 'IN') return String(value).split(',').includes(actual);
  if (op === '!=') return actual !== String(value);
  return actual === String(value);
}

export function apis(db, hooks = {}) {
  class GlideRecord {
    constructor(table) {
      this.meta = { table, filters: [], order: null, limit: Infinity, result: [], at: -1, values: {}, abort: false };
      return new Proxy(this, {
        get(target, key, self) {
          if (key in target) return Reflect.get(target, key, self);
          return target.meta.values[key] ?? '';
        },
        set(target, key, value) {
          target.meta.values[key] = value;
          return true;
        },
      });
    }
    addQuery(field, op, value) {
      this.meta.filters.push(value === undefined ? [field, '=', op] : [field, op, value]);
    }
    setLimit(n) { this.meta.limit = n; }
    orderBy(field) { this.meta.order = field; }
    query() {
      const m = this.meta;
      db.queries++;
      let found = rows(db, m.table).filter((r) => m.filters.every((f) => matches(r, f)));
      if (m.order) found.sort((a, b) => (a[m.order] > b[m.order] ? 1 : -1));
      m.result = found.slice(0, m.limit);
      db.rowsRead += m.result.length;
      m.at = -1;
    }
    hasNext() { return this.meta.at + 1 < this.meta.result.length; }
    next() {
      if (!this.hasNext()) return false;
      this.meta.values = { ...this.meta.result[++this.meta.at] };
      return true;
    }
    get(sysId) {
      db.queries++;
      const row = db.tables.get(this.meta.table)?.get(String(sysId));
      if (!row) return false;
      db.rowsRead++;
      this.meta.values = { ...row };
      return true;
    }
    initialize() { this.meta.values = {}; }
    getValue(field) { return this.meta.values[field] ?? null; }
    getUniqueValue() { return this.meta.values.sys_id ?? ''; }
    setAbortAction(flag) { this.meta.abort = flag; }
    insert() {
      const m = this.meta;
      if (hooks.before?.(m.table, 'insert', this) === false) return null;
      m.values.sys_id = insertRow(db, m.table, m.values);
      hooks.after?.(m.table, 'insert', this);
      return m.values.sys_id;
    }
    update() {
      const m = this.meta;
      const previous = db.tables.get(m.table).get(m.values.sys_id);
      db.tables.get(m.table).set(m.values.sys_id, { ...m.values });
      hooks.after?.(m.table, 'update', this, previous);
      return m.values.sys_id;
    }
  }

  class GlideAggregate {
    constructor(table) { this.table = table; this.filters = []; this.group = null; this.result = []; this.at = -1; }
    addQuery(field, op, value) {
      this.filters.push(value === undefined ? [field, '=', op] : [field, op, value]);
    }
    addAggregate() {}
    groupBy(field) { this.group = field; }
    query() {
      db.queries++;
      const counts = new Map();
      for (const row of rows(db, this.table)) {
        if (!this.filters.every((f) => matches(row, f))) continue;
        const key = this.group ? row[this.group] : '';
        counts.set(key, (counts.get(key) ?? 0) + 1);
      }
      this.result = [...counts];
      db.rowsRead += this.result.length;
    }
    next() { return ++this.at < this.result.length; }
    getValue(field) { return field === this.group ? this.result[this.at][0] : null; }
    getAggregate() { return String(this.result[this.at][1]); }
  }

  const Class = {
    create: () => function () { this.initialize.apply(this, arguments); },
  };

  return { GlideRecord, GlideAggregate, Class };
}

export function run(script, filename, context) {
  const sandbox = vm.createContext({ ...context });
  vm.runInContext(script, sandbox, { filename, timeout: 2000 });
  return sandbox;
}
