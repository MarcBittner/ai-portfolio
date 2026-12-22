import { setTimeout as sleep } from 'node:timers/promises';
import { createIndexes, enqueue, QueueFull, type Advisory, type Store } from './store.js';

type Lib = { name: string; version: string; supplier: string; license?: string; type?: string; weights?: string; uses?: Lib[] };

const lib = (name: string, version: string, supplier: string, uses: Lib[] = [], license = 'Apache-2.0'): Lib => ({ name, version, supplier, uses, license });

const parsekit = lib('parsekit', '2.4.1', 'Northwind Libraries', [], 'MIT');
const httpcore = lib('httpcore-lite', '5.1.0', 'Lumen Open Source', [parsekit]);
const tlsbridge = lib('tlsbridge', '1.0.9', 'Lumen Open Source');
const logfmt = lib('logfmt-plus', '3.2.0', 'Cobalt Tools', [], 'MIT');
const imaging = lib('imagecodec', '7.0.2', 'Pinecrest Media', [parsekit], 'BSD-3-Clause');
const triage: Lib = { name: 'triage-classifier', version: '0.3.0', supplier: 'public model hub', license: 'not stated', type: 'machine-learning-model', weights: 'pickle' };
const embed: Lib = { name: 'text-embedder', version: '1.2.0', supplier: 'Harbor AI', license: 'Apache-2.0', type: 'machine-learning-model', weights: 'safetensors' };

export const PRODUCTS: [string, string, Lib[]][] = [
  ['fleet-gateway', '4.2.0', [httpcore, tlsbridge, logfmt]],
  ['field-mobile-app', '2.9.1', [lib('sync-client', '1.8.0', 'Cobalt Tools', [httpcore]), imaging]],
  ['claims-portal', '7.0.3', [lib('report-builder', '4.0.0', 'Pinecrest Media', [imaging]), logfmt]],
  ['support-assistant', '1.3.0', [lib('inference-server', '0.9.4', 'Harbor AI', [httpcore]), triage, embed]],
  ['billing-service', '3.3.7', [lib('ledger-sdk', '2.0.1', 'Ridgeline Software', [tlsbridge]), logfmt]],
];

export function cycloneDx(product: string, version: string, direct: Lib[]): string {
  const components = new Map<string, unknown>();
  const dependencies = new Map<string, string[]>();
  const ref = (l: Lib) => `${l.name}@${l.version}`;
  const walk = (l: Lib) => {
    if (components.has(ref(l))) return;
    components.set(ref(l), {
      'bom-ref': ref(l),
      type: l.type ?? 'library',
      name: l.name,
      version: l.version,
      supplier: { name: l.supplier },
      licenses: l.license && l.license !== 'not stated' ? [{ license: { id: l.license } }] : [],
      properties: l.weights ? [{ name: 'model:serialization', value: l.weights }] : [],
    });
    dependencies.set(ref(l), (l.uses ?? []).map(ref));
    (l.uses ?? []).forEach(walk);
  };
  direct.forEach(walk);
  return JSON.stringify({
    bomFormat: 'CycloneDX',
    specVersion: '1.5',
    metadata: { component: { 'bom-ref': product, type: 'application', name: product, version } },
    components: [...components.values()],
    dependencies: [{ ref: product, dependsOn: direct.map(ref) }, ...[...dependencies].map(([r, dependsOn]) => ({ ref: r, dependsOn }))],
  });
}

export function syntheticSbom(serial: number, size = 60): string {
  const base = Array.from({ length: size - 1 }, (_, i) => lib(`pkg-${(serial * 7 + i) % 400}`, `1.${(serial + i) % 9}.0`, 'Load Test Supplier'));
  if (serial % 5 === 0) base.push(parsekit);
  else base.push(logfmt);
  return cycloneDx(`load-service-${String((serial % 40) + 1).padStart(2, '0')}`, `0.0.${serial}`, base);
}

export const ADVISORY: Omit<Advisory, 'publishedAt'> = {
  _id: 'DEMO-2026-0001',
  component: 'parsekit',
  fixedIn: '2.4.3',
  severity: 'critical',
  summary: 'A crafted header makes parsekit run code from the request.',
};

const OLD_ADVISORY: Omit<Advisory, 'publishedAt'> = {
  _id: 'DEMO-2025-0412',
  component: 'tlsbridge',
  fixedIn: '1.1.0',
  severity: 'high',
  summary: 'Certificate name check can be skipped.',
};

export type LoadRun = { batch: string; requested: number; accepted: number; pushedBack: number; startedAt: number; feeding: boolean };

export function makeDemo(store: Store) {
  let run: LoadRun | null = null;
  let serial = 0;
  let generation = 0;

  return {
    get run() {
      return run;
    },
    async reset() {
      generation++;
      run = null;
      await Promise.all([store.jobs.deleteMany({}), store.components.deleteMany({}), store.products.deleteMany({}), store.advisories.deleteMany({})]);
      await createIndexes(store);
      await store.advisories.insertOne({ ...OLD_ADVISORY, publishedAt: new Date() });
      for (const [product, version, direct] of PRODUCTS) await enqueue(store, cycloneDx(product, version, direct), { label: 'supplier upload' });
    },
    load(count: number): LoadRun {
      if (run?.feeding) return run;
      const mine = generation;
      const current: LoadRun = { batch: `run-${Date.now()}`, requested: count, accepted: 0, pushedBack: 0, startedAt: Date.now(), feeding: true };
      run = current;
      void (async () => {
        while (current.accepted < current.requested && mine === generation) {
          try {
            await enqueue(store, syntheticSbom(++serial), { label: 'load test', batch: current.batch });
            current.accepted++;
          } catch (err) {
            if (!(err instanceof QueueFull)) throw err;
            current.pushedBack++;
            await sleep(100);
          }
        }
      })()
        .catch((err) => console.error('load', err))
        .finally(() => (current.feeding = false));
      return current;
    },
  };
}
