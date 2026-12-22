export type Component = {
  ref: string;
  name: string;
  version: string;
  type: 'library' | 'model' | 'data' | 'application';
  license: string;
  supplier: string;
  weights: string;
};

export type Sbom = {
  format: 'CycloneDX' | 'SPDX';
  product: string;
  version: string;
  rootRef: string;
  components: Component[];
  edges: Record<string, string[]>;
};

export class InvalidSbom extends Error {}

export const MAX_COMPONENTS = 5000;

type Obj = Record<string, unknown>;
const obj = (v: unknown): Obj => (v && typeof v === 'object' && !Array.isArray(v) ? (v as Obj) : {});
const list = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);
const str = (v: unknown): string => (typeof v === 'string' ? v : '');

const need = (value: string, what: string): string => {
  if (!value) throw new InvalidSbom(`missing ${what}`);
  return value;
};

export function parseSbom(raw: string): Sbom {
  let doc: Obj;
  try {
    doc = obj(JSON.parse(raw));
  } catch {
    throw new InvalidSbom('not valid JSON');
  }
  const sbom = doc.bomFormat === 'CycloneDX' ? cycloneDx(doc) : str(doc.spdxVersion) ? spdx(doc) : null;
  if (!sbom) throw new InvalidSbom('neither CycloneDX (bomFormat) nor SPDX (spdxVersion)');
  if (sbom.components.length > MAX_COMPONENTS) throw new InvalidSbom(`more than ${MAX_COMPONENTS} components`);
  const refs = new Set<string>();
  for (const c of sbom.components) {
    if (refs.has(c.ref)) throw new InvalidSbom(`duplicate component ref ${c.ref}`);
    refs.add(c.ref);
  }
  return sbom;
}

function cycloneDx(doc: Obj): Sbom {
  const root = obj(obj(doc.metadata).component);
  const components = list(doc.components).map((item): Component => {
    const c = obj(item);
    const name = need(str(c.name), 'component name');
    const version = str(c.version) || 'unknown';
    const properties = list(c.properties).map(obj);
    const type = str(c.type);
    return {
      ref: str(c['bom-ref']) || `${name}@${version}`,
      name,
      version,
      type: type === 'machine-learning-model' ? 'model' : type === 'data' ? 'data' : type === 'application' ? 'application' : 'library',
      license: str(obj(obj(list(c.licenses)[0]).license).id) || 'not stated',
      supplier: str(obj(c.supplier).name) || 'not stated',
      weights: str(properties.find((p) => p.name === 'model:serialization')?.value),
    };
  });
  const edges: Record<string, string[]> = {};
  for (const item of list(doc.dependencies)) {
    const d = obj(item);
    edges[str(d.ref)] = list(d.dependsOn).map(str);
  }
  return {
    format: 'CycloneDX',
    product: need(str(root.name), 'metadata.component.name'),
    version: need(str(root.version), 'metadata.component.version'),
    rootRef: str(root['bom-ref']) || str(root.name),
    components,
    edges,
  };
}

function spdx(doc: Obj): Sbom {
  const packages = list(doc.packages).map(obj);
  const edges: Record<string, string[]> = {};
  let rootRef = str(list(doc.documentDescribes)[0]);
  for (const item of list(doc.relationships)) {
    const r = obj(item);
    const from = str(r.spdxElementId);
    const to = str(r.relatedSpdxElement);
    if (r.relationshipType === 'DESCRIBES') rootRef ||= to;
    if (r.relationshipType === 'DEPENDS_ON') (edges[from] ??= []).push(to);
  }
  const root = packages.find((p) => p.SPDXID === rootRef);
  if (!root) throw new InvalidSbom('no described root package');
  return {
    format: 'SPDX',
    product: need(str(root.name), 'root package name'),
    version: need(str(root.versionInfo), 'root package version'),
    rootRef,
    components: packages
      .filter((p) => p !== root)
      .map((p) => ({
        ref: need(str(p.SPDXID), 'SPDXID'),
        name: need(str(p.name), 'package name'),
        version: str(p.versionInfo) || 'unknown',
        type: 'library' as const,
        license: str(p.licenseConcluded) || 'not stated',
        supplier: str(p.supplier).replace(/^Organization: /, '') || 'not stated',
        weights: '',
      })),
    edges,
  };
}

/** Shortest chain of refs from the product to the component, both ends included. */
export function pathTo(edges: Record<string, string[]>, rootRef: string, target: string): string[] {
  const from = new Map<string, string>([[rootRef, '']]);
  const queue = [rootRef];
  for (let i = 0; i < queue.length; i++) {
    const node = queue[i]!;
    if (node === target) break;
    for (const next of edges[node] ?? []) {
      if (!from.has(next)) {
        from.set(next, node);
        queue.push(next);
      }
    }
  }
  if (!from.has(target)) return [];
  const path: string[] = [];
  for (let node = target; node; node = from.get(node)!) path.unshift(node);
  return path;
}

export function isBefore(version: string, fixedIn: string): boolean {
  const parts = (v: string) => v.split(/[.+-]/).map((p) => Number.parseInt(p, 10) || 0);
  const a = parts(version);
  const b = parts(fixedIn);
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    const d = (a[i] ?? 0) - (b[i] ?? 0);
    if (d) return d < 0;
  }
  return false;
}
