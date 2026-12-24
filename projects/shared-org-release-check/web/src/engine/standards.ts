import { tokenize, type Token } from './tokens';
import { componentKey, type Component } from './org';
import type { Finding, Release, Severity } from './types';

export const STANDARDS: { id: string; title: string; severity: Severity }[] = [
  { id: 'unreadable', title: 'Every file can be read', severity: 'block' },
  { id: 'org-wide-access', title: 'No org-wide view or modify access', severity: 'block' },
  { id: 'query-in-loop', title: 'No SOQL or DML inside a loop', severity: 'block' },
  { id: 'soql-injection', title: 'No SOQL built from unescaped text', severity: 'block' },
  { id: 'same-component', title: 'One owner per component in a release', severity: 'block' },
  { id: 'hardcoded-id', title: 'No record Ids written into code or metadata', severity: 'warn' },
  { id: 'without-sharing', title: 'No class declared without sharing', severity: 'warn' },
  { id: 'one-trigger', title: 'One trigger per object', severity: 'warn' },
  { id: 'fault-path', title: 'After-save flow updates have a fault path', severity: 'warn' },
];

export const defaultStandards = (): Release['standards'] =>
  Object.fromEntries(STANDARDS.map((s) => [s.id, s.severity]));

const RECORD_ID = /^(001|003|005|006|00D|00e|00G|012|500|0PS|a[0-9A-Za-z]{2})[A-Za-z0-9]{12}([A-Za-z0-9]{3})?$/;

function queriesInLoops(tokens: Token[]): number | null {
  const word = (i: number) => tokens[i]?.text.toLowerCase() ?? '';
  const match = (i: number, open: string, close: string) => {
    let depth = 0;
    for (; i < tokens.length; i++) {
      if (tokens[i].text === open) depth++;
      if (tokens[i].text === close && --depth === 0) return i;
    }
    return tokens.length;
  };
  for (let i = 0; i < tokens.length; i++) {
    if (tokens[i].type !== 'name' || !['for', 'while'].includes(word(i)) || word(i + 1) !== '(') continue;
    // The loop header may hold a query: that one runs once.
    let start = match(i + 1, '(', ')') + 1;
    const end = word(start) === '{' ? match(start, '{', '}') : tokens.findIndex((t, j) => j > start && t.text === ';');
    for (; start < (end < 0 ? tokens.length : end); start++) {
      const w = word(start);
      const query = w === '[' && ['select', 'find'].includes(word(start + 1));
      const dml = ['insert', 'update', 'delete', 'upsert', 'undelete'].includes(w) && tokens[start + 1]?.type === 'name' && word(start - 1) !== '.';
      const database = w === 'database' && word(start + 1) === '.';
      if (query || dml || database) return tokens[start].line;
    }
  }
  return null;
}

function unescapedQuery(tokens: Token[]): number | null {
  const word = (i: number) => tokens[i]?.text.toLowerCase() ?? '';
  const escape = (i: number) => word(i) === 'string' && word(i + 1) === '.' && word(i + 2) === 'escapesinglequotes';
  const safe = new Set<string>();
  const built = new Set<string>();
  // A name joined to text that did not come from escapeSingleQuotes.
  const joins = (from: number, to: number) => {
    for (let i = from; i < to; i++) {
      const joined = word(i) === '+' || word(i) === '+=';
      if (joined && tokens[i + 1]?.type === 'name' && !escape(i + 1) && !safe.has(word(i + 1))) return true;
    }
    return false;
  };
  for (let i = 1; i < tokens.length; i++) {
    if (word(i) !== '=' && word(i) !== '+=') continue;
    let end = i;
    while (end < tokens.length && word(end) !== ';') end++;
    const plus = tokens.slice(i + 1, end).some((t) => t.text === '+');
    if (word(i) === '=' && escape(i + 1) && !plus) safe.add(word(i - 1));
    else if (joins(i, end)) built.add(word(i - 1));
  }
  for (let i = 0; i < tokens.length; i++) {
    if (word(i) !== 'database' || !/^(count|get)?query/.test(word(i + 2)) || word(i + 3) !== '(') continue;
    let end = i + 4;
    for (let depth = 1; end < tokens.length && depth > 0; end++) depth += word(end) === '(' ? 1 : word(end) === ')' ? -1 : 0;
    if (joins(i + 4, end) || tokens.slice(i + 4, end).some((t) => t.type === 'name' && built.has(t.text.toLowerCase()))) return tokens[i].line;
  }
  return null;
}

function check(c: Component, report: (standard: string, message: string) => void) {
  if (c.unreadable) return report('unreadable', `${c.path}: ${c.unreadable}`);
  if (c.kind === 'permset') {
    const p = c.permissionSet;
    const wide = [
      ...(p.userPermissions ?? []).filter((u: any) => u.enabled === 'true' && /^(ViewAllData|ModifyAllData)$/.test(u.name)).map((u: any) => u.name),
      ...(p.objectPermissions ?? []).flatMap((o: any) =>
        ['viewAllRecords', 'modifyAllRecords'].filter((k) => o[k] === 'true').map((k) => `${k} on ${o.object}`)),
    ];
    if (wide.length) report('org-wide-access', `${c.name} grants ${wide.join(', ')}. Holders reach records that sharing rules would hide from them.`);
  }
  if (c.kind === 'trigger' || c.kind === 'class') {
    let tokens: Token[];
    try {
      tokens = tokenize(c.text);
    } catch (e) {
      return report('unreadable', `${c.path}: ${(e as Error).message}`);
    }
    const loop = queriesInLoops(tokens);
    if (loop) report('query-in-loop', `${c.name} line ${loop} queries or writes inside a loop. A bulk load will hit the governor limit.`);
    const injection = unescapedQuery(tokens);
    if (injection) report('soql-injection', `${c.name} line ${injection} joins text into SOQL. Use a bind variable or String.escapeSingleQuotes.`);
    const sharing = tokens.findIndex((t, i) => t.text.toLowerCase() === 'without' && tokens[i + 1]?.text.toLowerCase() === 'sharing');
    if (sharing >= 0) report('without-sharing', `${c.name} is declared without sharing: it reads and writes past the user's record access.`);
  }
  if (tokenizable(c).some((s) => RECORD_ID.test(s) && /\d{3}/.test(s))) {
    report('hardcoded-id', `${c.name} contains a record Id. Ids differ between sandbox and production.`);
  }
  if (c.kind === 'flow' && c.flow?.timing === 'after') {
    const updates = [...c.flow.nodes.values()].filter((n) => n.type === 'recordUpdates');
    if (updates.some((n) => !n.node.faultConnector)) report('fault-path', `${c.name} updates a record with no fault path: a refusal reaches the user as an unhandled error.`);
  }
}

function tokenizable(c: Component): string[] {
  if (c.kind === 'trigger' || c.kind === 'class') {
    try {
      return tokenize(c.text).filter((t) => t.type === 'string').map((t) => t.text);
    } catch {
      return [];
    }
  }
  return c.text.match(/[A-Za-z0-9]{15,18}/g) ?? [];
}

/** Checks what the chosen change sets bring, not what production already holds. */
export function review(release: Release, selected: string[], org: Component[], incoming: Component[][]): Finding[] {
  const findings: Finding[] = [];
  const add = (standard: string, set: string, path: string, message: string) => {
    const severity = release.standards[standard] ?? 'block';
    if (severity !== 'off') findings.push({ id: `${standard}:${set}:${path}`, standard, severity, set, path, message });
  };
  const seen = new Map<string, Component>();
  for (const files of incoming) {
    for (const c of files) {
      if (!selected.includes(c.set)) continue;
      check(c, (standard, message) => add(standard, c.set, c.path, message));
      if (c.kind === 'companion') continue;
      const key = componentKey(c);
      const other = seen.get(key);
      if (other && other.set !== c.set && other.text !== c.text) {
        add('same-component', c.set, c.path, `${c.name} is also in the ${teamOf(release, other.set)} change set with different content. The later deploy silently wins.`);
      }
      seen.set(key, c);
      if (c.kind === 'trigger' && !c.unreadable) {
        const others = org.filter((o) => o.kind === 'trigger' && o.object.toLowerCase() === c.object.toLowerCase() && o.name !== c.name);
        if (others.length) add('one-trigger', c.set, c.path, `${c.name} is another trigger on ${c.object}, beside ${others.map((o) => o.name).join(', ')}. Salesforce does not promise which runs first.`);
      }
    }
  }
  return findings;
}

export const teamOf = (release: Release, set: string) =>
  release.changeSets.find((c) => c.id === set)?.team ?? (set === 'production' ? 'Production' : set);
