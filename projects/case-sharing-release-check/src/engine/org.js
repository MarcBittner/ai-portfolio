import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { buildOrg, MetadataError } from './metadata.js';
import { matrix, explain } from './access.js';
import { releaseCheck } from './release.js';
import { evidence } from './evidence.js';

function readTree(dir) {
  const out = {};
  const walk = (d) => {
    for (const name of readdirSync(d).sort()) {
      const path = join(d, name);
      if (statSync(path).isDirectory()) walk(path);
      else out[relative(dir, path)] = readFileSync(path, 'utf8');
    }
  };
  walk(dir);
  return out;
}

export function loadWorkspace(root) {
  const base = readTree(join(root, 'force-app/main/default'));
  const data = JSON.parse(readFileSync(join(root, 'data.json'), 'utf8'));
  const changes = JSON.parse(readFileSync(join(root, 'changes.json'), 'utf8')).map((c) => {
    const tree = readTree(join(root, 'changes', c.id));
    const files = {};
    const fixed = {};
    for (const [path, text] of Object.entries(tree)) {
      if (path.startsWith('fixed/')) fixed[path.slice(6)] = text;
      else files[path] = text;
    }
    return { ...c, files, fixed: Object.keys(fixed).length ? fixed : null };
  });
  const before = buildOrg(base);

  return {
    summary() {
      return {
        users: data.users.map((u) => ({ ...u, roleLabel: before.roles[u.role]?.label || 'No role' })),
        cases: data.cases,
        matrix: matrix(before, data),
        sharing: before.sharing,
        changes: changes.map((c) => ({
          id: c.id,
          title: c.title,
          ask: c.ask,
          fixed: c.fixed,
          files: Object.entries(c.files).map(([path, text]) => ({ path, text, current: base[path] || '' }))
        }))
      };
    },
    access(userId, caseId) {
      return explain(before, data, userId, caseId);
    },
    check(changeId, edits = {}) {
      const change = changes.find((c) => c.id === changeId);
      if (!change) return null;
      const files = { ...change.files };
      for (const [path, text] of Object.entries(edits)) {
        if (!(path in files)) throw new MetadataError(`${path} is not part of ${changeId}`);
        files[path] = String(text);
      }
      const after = buildOrg({ ...base, ...files });
      const result = releaseCheck(before, after, data);
      return { ...result, evidence: evidence(change, Object.keys(files), result) };
    }
  };
}
