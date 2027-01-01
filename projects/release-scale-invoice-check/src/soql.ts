import { CannotCheck } from './errors.js';
import { OBJECTS, type Field } from './schema.js';

/** One SELECT, turned into SQL. `binds` names the Apex variables its `?` marks take, in order. */
export interface Query { object: string; sql: string; binds: { name: string; id: boolean; list: boolean; line: number }[]; fields: Field[]; parents: Field[] }

export function compileQuery(text: string, firstLine: number): Query {
  const tokens = [...text.matchAll(/'(?:\\.|[^'\\])*'|[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*|\d+|:|=|[(),]|\S/g)].map((m) => ({ t: m[0], at: m.index }));
  let i = 0;
  const line = () => firstLine + text.slice(0, tokens[Math.min(i, tokens.length - 1)]?.at ?? 0).split('\n').length - 1;
  const no = (what: string): never => { throw new CannotCheck(`Line ${line()}: ${what} in a query is not run by this checker.`, line()); };
  const peek = () => tokens[i]?.t.toLowerCase();
  const take = () => tokens[i++]?.t ?? no('an unfinished clause');
  const accept = (word: string) => peek() === word && ++i > 0;
  const expect = (word: string) => { if (!accept(word)) no(`"${tokens[i]?.t ?? 'the end'}"`); };
  const binds: Query['binds'] = [];
  let aliases = 0;

  function select(top: boolean): Omit<Query, 'binds'> {
    expect('select');
    const names: string[] = [];
    do names.push(take()); while (accept(','));
    expect('from');
    const from = take();
    const object = OBJECTS.get(from.toLowerCase());
    if (!object || object.name === 'Invoice__c') return no(`reading ${from}`);
    const alias = `q${aliases++}`;
    const table = object.name === 'Time_Entry__c' ? 'entry' : 'matter';
    const find = (name: string) => object.fields.get(name.toLowerCase()) ?? no(`the field ${name} of ${object.name}`);
    const fields: Field[] = [], parents: Field[] = [], columns: string[] = [];
    let join = '';
    for (const name of names) {
      const [first, second, third] = name.split('.');
      if (third) no(`the path ${name}`);
      if (second) {
        const parent = find(first);
        if (!parent.parent) no(`the path ${name}`);
        const field = OBJECTS.get(parent.type.toLowerCase())!.fields.get(second.toLowerCase()) ?? no(`the field ${name}`);
        join = ` JOIN matter p${alias} ON p${alias}.id = ${alias}.${parent.parent}`;
        parents.push(field);
        columns.push(`p${alias}.${field.column} AS "p_${field.name}"`);
      } else {
        const field = find(first);
        if (!field.column || field.name === 'Open_Key__c') no(`selecting ${name}`);
        fields.push(field);
        columns.push(`${alias}.${field.column} AS "${field.name}"`);
      }
    }
    if (!top && columns.length !== 1) no('a subquery with several fields');
    const where: string[] = [];
    if (accept('where')) {
      do where.push(condition(alias, find(take()))); while (accept('and'));
    }
    let order = '';
    if (accept('order')) {
      expect('by');
      const field = find(take());
      if (!field.column || field.name === 'Open_Key__c') no('this ORDER BY');
      order = ` ORDER BY ${alias}.${field.column}, ${alias}.id`;
      accept('asc');
    } else if (top) order = ` ORDER BY ${alias}.id`;
    const limit = accept('limit') ? take() : '';
    if (limit && !/^\d+$/.test(limit)) no(`LIMIT ${limit}`);
    const sql = `SELECT ${columns.join(', ')} FROM ${table} ${alias}${join}${where.length ? ` WHERE ${where.join(' AND ')}` : ''}${order}${limit ? ` LIMIT ${limit}` : ''}`;
    return { object: object.name, sql, fields, parents };
  }

  function condition(alias: string, field: Field): string {
    if (!field.column) no(`a condition on ${field.name}`);
    const column = `${alias}.${field.column}`;
    const op = take().toLowerCase();
    if (op === '=') {
      const value = take();
      if (field.name === 'Billed__c' && /^(true|false)$/i.test(value)) return `${column} = ${value.toLowerCase() === 'true' ? 1 : 0}`;
      if (field.name === 'Open_Key__c' && value === "'OPEN'") return `${column} = 0`;
      if (value === ':' && field.type === 'Id') return `${column} = ${bind(false)}`;
      return no(`comparing ${field.name} with ${value}`);
    }
    if (op !== 'in' || field.type !== 'Id') return no(`"${op}"`);
    if (accept(':')) return `${column} IN (SELECT value FROM json_each(${bind(true)}))`;
    expect('(');
    const inner = select(false);
    expect(')');
    return `${column} IN (${inner.sql})`;
  }

  function bind(list: boolean): string {
    const [name, field, more] = take().split('.');
    if (more || (field && field.toLowerCase() !== 'id')) no('this bind variable');
    binds.push({ name, id: !!field, list, line: line() });
    return '?';
  }

  const query = select(true);
  if (i < tokens.length) no(`"${tokens[i].t}"`);
  return { ...query, binds };
}
