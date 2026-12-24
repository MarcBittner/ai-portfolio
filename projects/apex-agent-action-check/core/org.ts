import { XMLParser, XMLValidator } from 'fast-xml-parser';
import { prim, NULL, type Prim } from './values';

export interface FieldDef { name: string; type: string; target?: string; relationship?: string; childName?: string }
export interface ObjectDef {
  name: string; label: string; sharing: 'Private' | 'PublicReadOnly' | 'PublicReadWrite';
  customerPath: string | null; fields: Map<string, FieldDef>;
}
export interface Row { id: string; object: string; agent: 'none' | 'read' | 'edit'; values: Map<string, string | number | boolean | null> }
export interface ObjectPermission { read: boolean; create: boolean; edit: boolean; delete: boolean; viewAll: boolean; modifyAll: boolean }
export interface Org {
  today: string; verifiedCustomer: string; otherCustomer: string;
  objects: Map<string, ObjectDef>; rows: Row[];
  permissions: { objects: Map<string, ObjectPermission>; fields: Map<string, { read: boolean; edit: boolean }> };
}

const NO_ACCESS: ObjectPermission = { read: false, create: false, edit: false, delete: false, viewAll: false, modifyAll: false };
const MAX_ROWS = 2000;
const TYPES = /^(Text|AutoNumber|Picklist|Phone|Email|Url|Currency|Number|Checkbox|Date|DateTime|Lookup\((\w+)(?:,\s*(\w+))?\))$/;
const ID = /^[A-Za-z0-9]{15}([A-Za-z0-9]{3})?$/;

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);

export function parseOrg(recordsText: string, permissionXml: string): Org {
  const bad = (m: string) => new Error(`Org records: ${m}`);
  let raw: unknown;
  try { raw = JSON.parse(recordsText); } catch (e) { throw bad(`not valid JSON (${(e as Error).message})`); }
  if (!isObject(raw) || !isObject(raw.objects) || !isObject(raw.records)) throw bad('needs "objects" and "records".');

  const objects = new Map<string, ObjectDef>();
  for (const [name, def] of Object.entries(raw.objects)) {
    if (!isObject(def) || !isObject(def.fields)) throw bad(`${name} needs "fields".`);
    const fields = new Map<string, FieldDef>([['id', { name: 'Id', type: 'Id' }]]);
    for (const [field, type] of Object.entries(def.fields)) {
      const m = TYPES.exec(String(type));
      if (!m) throw bad(`${name}.${field} has the unknown type "${type}".`);
      fields.set(field.toLowerCase(), {
        name: field, type: m[2] ? 'Lookup' : m[1], target: m[2], childName: m[3],
        relationship: m[2] ? (field.endsWith('__c') ? field.replace(/__c$/, '__r') : field.replace(/Id$/, '')) : undefined,
      });
    }
    const sharing = def.sharing ?? 'Private';
    if (sharing !== 'Private' && sharing !== 'PublicReadOnly' && sharing !== 'PublicReadWrite') throw bad(`${name} has the unknown sharing "${sharing}".`);
    objects.set(name.toLowerCase(), {
      name, label: String(def.label ?? name), sharing, fields,
      customerPath: typeof def.customerPath === 'string' ? def.customerPath : null,
    });
  }
  for (const o of objects.values()) for (const f of o.fields.values()) {
    if (f.target && !objects.has(f.target.toLowerCase())) throw bad(`${o.name}.${f.name} points at ${f.target}, which is not listed.`);
  }

  const rows: Row[] = [];
  const seen = new Set<string>();
  for (const [name, items] of Object.entries(raw.records)) {
    const def = objects.get(name.toLowerCase());
    if (!def) throw bad(`there are records for ${name}, which is not in "objects".`);
    if (!Array.isArray(items)) throw bad(`${name} must be a list.`);
    for (const item of items) {
      if (!isObject(item) || typeof item.Id !== 'string' || !ID.test(item.Id)) throw bad(`a ${name} record has no valid 15 or 18 character Id.`);
      if (seen.has(item.Id)) throw bad(`Id ${item.Id} is used twice.`);
      seen.add(item.Id);
      const agent = item._agent ?? 'read';
      if (agent !== 'none' && agent !== 'read' && agent !== 'edit') throw bad(`${item.Id} has the unknown _agent "${agent}".`);
      const values: Row['values'] = new Map([['id', item.Id]]);
      for (const [field, value] of Object.entries(item)) {
        if (field === 'Id' || field === '_agent') continue;
        if (!def.fields.has(field.toLowerCase())) throw bad(`${name} has no field ${field}.`);
        if (value !== null && typeof value === 'object') throw bad(`${item.Id}.${field} must be a single value.`);
        values.set(field.toLowerCase(), value as string | number | boolean | null);
      }
      rows.push({ id: item.Id, object: def.name, agent, values });
    }
  }
  if (rows.length > MAX_ROWS) throw bad(`more than ${MAX_ROWS} records.`);

  const today = String(raw.today ?? '');
  if (!/^\d{4}-\d\d-\d\d$/.test(today)) throw bad('"today" must be a date like 2026-03-16.');
  const org: Org = {
    today, verifiedCustomer: String(raw.verifiedCustomer), otherCustomer: String(raw.otherCustomer), objects, rows,
    permissions: parsePermissions(permissionXml),
  };
  for (const who of ['verifiedCustomer', 'otherCustomer'] as const) {
    if (!rows.some((r) => r.object === 'Contact' && r.id === org[who])) throw bad(`"${who}" must be the Id of a Contact record.`);
  }
  if (accountOf(org, org.verifiedCustomer) === accountOf(org, org.otherCustomer)) throw bad('the two customers must belong to different accounts.');
  return org;
}

function parsePermissions(xml: string): Org['permissions'] {
  const valid = XMLValidator.validate(xml);
  if (valid !== true) throw new Error(`Permission set: line ${valid.err.line}: ${valid.err.msg}`);
  const asList = (v: unknown): Record<string, unknown>[] => (Array.isArray(v) ? v : v === undefined ? [] : [v]).filter(isObject);
  const root = new XMLParser({ processEntities: false }).parse(xml)?.PermissionSet;
  if (!isObject(root)) throw new Error('Permission set: the file has no <PermissionSet>.');
  const yes = (v: unknown) => v === true || v === 'true';
  const objects = new Map<string, ObjectPermission>();
  for (const p of asList(root.objectPermissions)) {
    objects.set(String(p.object).toLowerCase(), {
      read: yes(p.allowRead), create: yes(p.allowCreate), edit: yes(p.allowEdit), delete: yes(p.allowDelete),
      viewAll: yes(p.viewAllRecords) || yes(p.modifyAllRecords), modifyAll: yes(p.modifyAllRecords),
    });
  }
  const fields = new Map<string, { read: boolean; edit: boolean }>();
  for (const p of asList(root.fieldPermissions)) {
    fields.set(String(p.field).toLowerCase(), { read: yes(p.readable) || yes(p.editable), edit: yes(p.editable) });
  }
  return { objects, fields };
}

/** Each conversation starts from the same records. */
export const copyOrg = (org: Org): Org => ({ ...org, rows: org.rows.map((r) => ({ ...r, values: new Map(r.values) })) });

export const objectPermission = (org: Org, object: string) => org.permissions.objects.get(object.toLowerCase()) ?? NO_ACCESS;
/** Id and Name carry no field-level security of their own. */
const alwaysOn = (field: string) => /^(id|name)$/i.test(field);
export const canReadField = (org: Org, object: string, field: string) =>
  objectPermission(org, object).read && (alwaysOn(field) || !!org.permissions.fields.get(`${object}.${field}`.toLowerCase())?.read);
export const canEditField = (org: Org, object: string, field: string) =>
  alwaysOn(field) || !!org.permissions.fields.get(`${object}.${field}`.toLowerCase())?.edit;

export function canSeeRow(org: Org, row: Row) {
  const def = org.objects.get(row.object.toLowerCase())!;
  return def.sharing !== 'Private' || objectPermission(org, row.object).viewAll || row.agent !== 'none';
}
export function canEditRow(org: Org, row: Row) {
  const def = org.objects.get(row.object.toLowerCase())!;
  return def.sharing === 'PublicReadWrite' || objectPermission(org, row.object).modifyAll || row.agent === 'edit';
}

export const findRow = (org: Org, id: unknown) => org.rows.find((r) => r.id === id);
export const rowName = (org: Org, id: string) => String(findRow(org, id)?.values.get('name') ?? id);

/** Follows `Invoice__r.Vendor__c` from a row; returns the raw value at the end. */
export function follow(org: Org, row: Row, path: string): string | number | boolean | null {
  const [head, ...rest] = path.split('.');
  if (!rest.length) return row.values.get(head.toLowerCase()) ?? null;
  const def = org.objects.get(row.object.toLowerCase())!;
  const lookup = [...def.fields.values()].find((f) => f.relationship?.toLowerCase() === head.toLowerCase());
  const parent = lookup && findRow(org, row.values.get(lookup.name.toLowerCase()));
  return parent ? follow(org, parent, rest.join('.')) : null;
}

export const accountOf = (org: Org, contactId: string) => findRow(org, contactId)?.values.get('accountid') ?? null;

/** 'none' for objects that hold no customer data, else the account the record belongs to (null when it belongs to nobody). */
export function ownerOf(org: Org, row: Row): string | null | 'none' {
  const def = org.objects.get(row.object.toLowerCase())!;
  return def.customerPath === null ? 'none' : (follow(org, row, def.customerPath) as string | null);
}

const KIND: Record<string, Prim['k']> = { Id: 'id', Lookup: 'id', Currency: 'decimal', Number: 'decimal', Checkbox: 'boolean', Date: 'date' };
export function toPrim(def: FieldDef, value: string | number | boolean | null | undefined, src: Prim['src']): Prim {
  if (value === null || value === undefined) return { ...NULL, src };
  if (def.type === 'DateTime') return prim('datetime', Date.parse(String(value)), src);
  return prim(KIND[def.type] ?? 'string', KIND[def.type] === 'decimal' ? Number(value) : value, src);
}
