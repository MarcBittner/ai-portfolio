import { MAX_CHANGE_SETS } from './analyze';
import type { ChangeSet, Release, Save, SourceFile } from './types';

export const MAX_BYTES = 100_000;
export const MAX_FILES = 40;

export function newChangeSet(release: Release, team: string, object: string, files: SourceFile[]): ChangeSet {
  const name = team.trim().slice(0, 40);
  if (!name) throw new Error('Give the team a name.');
  if (release.changeSets.length >= MAX_CHANGE_SETS) throw new Error(`At most ${MAX_CHANGE_SETS} change sets in one window. Reset the sample to start again.`);
  if (!files.length) throw new Error('Add at least one file.');
  if (files.length > MAX_FILES) throw new Error(`At most ${MAX_FILES} files in one change set.`);
  const placed = files.map((file) => {
    const path = file.path.trim();
    if (!path) throw new Error('Every file needs a name.');
    if (file.text.length > MAX_BYTES) throw new Error(`${path} is too large (limit ${MAX_BYTES / 1000} KB).`);
    const folder = /\.validationRule-meta\.xml$/i.test(path) ? 'validationRules' : /\.field-meta\.xml$/i.test(path) ? 'fields' : '';
    const bare = folder && !path.includes('objects/');
    return { path: bare ? `objects/${object.trim() || 'Case'}/${folder}/${path.split('/').pop()}` : path, text: file.text };
  });
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, '-') || 'set';
  let id = base;
  for (let i = 2; id === 'production' || release.changeSets.some((c) => c.id === id); i++) id = `${base}-${i}`;
  return { id, team: name, summary: 'Added by you', mustShip: false, files: placed };
}

export const savesText = (saves: Save[]) => JSON.stringify(saves, null, 2);

const isRecord = (v: unknown) =>
  typeof v === 'object' && v !== null && !Array.isArray(v) &&
  Object.values(v).every((x) => x === null || ['string', 'number', 'boolean'].includes(typeof x));

export function parseSaves(text: string, release: Release): Save[] {
  if (text.length > MAX_BYTES) throw new Error('The saves are too large.');
  let data: any;
  try {
    data = JSON.parse(text);
  } catch (e) {
    throw new Error(`Not valid JSON: ${(e as Error).message}`);
  }
  if (!Array.isArray(data) || data.length > 30) throw new Error('Expected a list of at most 30 saves.');
  if (!data.length) throw new Error('Keep at least one save: with none, nothing is checked.');
  const owners = ['production', ...release.changeSets.map((c) => c.id)];
  const ids = new Set<string>();
  data.forEach((s, i) => {
    const bad = (what: string) => {
      throw new Error(`Save ${i + 1}: ${what}`);
    };
    for (const key of ['id', 'name', 'object', 'owner']) if (typeof s?.[key] !== 'string' || !s[key]) bad(`"${key}" must be text.`);
    if (ids.has(s.id)) bad(`id "${s.id}" is used twice.`);
    ids.add(s.id);
    if (!owners.includes(s.owner)) bad(`owner must be one of ${owners.join(', ')}.`);
    if (typeof s.user?.profile !== 'string' || !Array.isArray(s.user?.permissions) || !s.user.permissions.every((p: unknown) => typeof p === 'string')) bad('"user" needs a profile and a list of permissions.');
    if (s.before !== null && !isRecord(s.before)) bad('"before" must be null or a record.');
    if (!isRecord(s.values)) bad('"values" must be a record of simple values.');
    if (!['saved', 'blocked'].includes(s.expect?.result)) bad('"expect.result" must be "saved" or "blocked".');
    if (s.expect.fields !== undefined && !isRecord(s.expect.fields)) bad('"expect.fields" must be a record.');
  });
  return data;
}
