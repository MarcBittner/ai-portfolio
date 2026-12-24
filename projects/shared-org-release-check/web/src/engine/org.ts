import { parseTrigger, type Trigger } from './apex';
import { parseFlow, type Flow } from './flow';
import { parseFormula, type Node } from './formula';
import type { Release, SourceFile } from './types';
import { parseXml } from './xml';

export type Kind = 'trigger' | 'class' | 'flow' | 'rule' | 'permset' | 'field' | 'permission' | 'companion' | 'other';

export interface Rule {
  name: string;
  object: string;
  active: boolean;
  tree: Node | null;
  formula: string;
  message: string;
  problem: string;
}

export interface Component {
  kind: Kind;
  name: string;
  object: string;
  path: string;
  set: string;
  text: string;
  trigger?: Trigger;
  flow?: Flow | null;
  rule?: Rule;
  permissionSet?: any;
  /** A trigger whose companion file says it is not active. */
  off?: boolean;
  /** Why the file could not be read at all. */
  unreadable?: string;
}

const SUFFIXES: [RegExp, Kind][] = [
  [/\.trigger$/i, 'trigger'],
  [/\.cls$/i, 'class'],
  [/\.flow-meta\.xml$/i, 'flow'],
  [/\.validationRule-meta\.xml$/i, 'rule'],
  [/\.permissionset-meta\.xml$/i, 'permset'],
  [/\.field-meta\.xml$/i, 'field'],
  [/\.customPermission-meta\.xml$/i, 'permission'],
  [/(\.(trigger|cls)-meta|^package)\.xml$/i, 'companion'],
];

const cache = new Map<string, Omit<Component, 'set'>>();

function read(file: SourceFile): Omit<Component, 'set'> {
  const key = `${file.path}\n${file.text}`;
  const hit = cache.get(key);
  if (hit) return hit;

  const parts = file.path.split('/');
  const base = parts[parts.length - 1];
  const [suffix, kind] = SUFFIXES.find(([re]) => re.test(base)) ?? [/$/, 'other' as Kind];
  const at = parts.indexOf('objects');
  const component: Omit<Component, 'set'> = {
    kind, name: base.replace(suffix, ''), object: at >= 0 ? (parts[at + 1] ?? '') : '', path: file.path, text: file.text,
  };
  try {
    if (kind === 'trigger') {
      component.trigger = parseTrigger(file.text);
      component.name = component.trigger.name;
      component.object = component.trigger.object;
    } else if (kind === 'flow') {
      component.flow = parseFlow(component.name, file.text);
      component.object = component.flow?.object ?? '';
    } else if (kind === 'rule') {
      const doc = parseXml(file.text, 'ValidationRule');
      if (!component.object) throw new Error('the path does not say which object: use objects/Case/validationRules/Name.validationRule-meta.xml');
      const rule: Rule = {
        name: component.name, object: component.object, active: doc.active !== 'false',
        formula: doc.errorConditionFormula ?? '', message: doc.errorMessage ?? '', tree: null, problem: '',
      };
      try {
        rule.tree = parseFormula(rule.formula);
      } catch (e) {
        rule.problem = (e as Error).message;
      }
      component.rule = rule;
    } else if (kind === 'permset') {
      component.permissionSet = parseXml(file.text, 'PermissionSet');
    } else if (kind === 'other') {
      throw new Error('not a kind of metadata this tool reads');
    }
  } catch (e) {
    component.unreadable = (e as Error).message;
  }
  if (cache.size > 500) cache.clear();
  cache.set(key, component);
  return component;
}

export const componentKey = (c: Pick<Component, 'kind' | 'object' | 'name' | 'path'>) =>
  c.kind === 'other' ? c.path.toLowerCase() : c.kind === 'companion' ? `companion:${c.path}`.toLowerCase() : `${c.kind}:${c.object}.${c.name}`.toLowerCase();

/** Production with the chosen change sets deployed over it, in queue order. */
export function assemble(release: Release, selected: string[]): Component[] {
  const org = new Map<string, Component>();
  const add = (files: SourceFile[], set: string) => {
    for (const file of files) {
      const c = { ...read(file), set };
      org.set(componentKey(c), c);
    }
  };
  add(release.production, 'production');
  for (const cs of release.changeSets) if (selected.includes(cs.id)) add(cs.files, cs.id);
  return [...org.values()].map((c) => {
    const companion = c.kind === 'trigger' && org.get(`companion:${c.path}-meta.xml`.toLowerCase());
    return companion && /<status>\s*(Inactive|Deleted)\s*</.test(companion.text) ? { ...c, off: true } : c;
  });
}

export const componentsOf = (files: SourceFile[], set: string): Component[] => files.map((f) => ({ ...read(f), set }));
