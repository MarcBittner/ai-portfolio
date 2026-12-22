import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cycloneDx, PRODUCTS } from '../src/demo.js';
import { InvalidSbom, isBefore, parseSbom, pathTo } from '../src/sbom.js';

test('CycloneDX keeps the dependency chain and model details', () => {
  const [product, version, direct] = PRODUCTS[3]!;
  const sbom = parseSbom(cycloneDx(product, version, direct));
  assert.equal(sbom.product, 'support-assistant');
  assert.deepEqual(pathTo(sbom.edges, sbom.rootRef, 'parsekit@2.4.1'), ['support-assistant', 'inference-server@0.9.4', 'httpcore-lite@5.1.0', 'parsekit@2.4.1']);
  assert.equal(sbom.components.find((c) => c.name === 'triage-classifier')?.weights, 'pickle');
});

test('SPDX is read into the same shape', () => {
  const sbom = parseSbom(
    JSON.stringify({
      spdxVersion: 'SPDX-2.3',
      documentDescribes: ['SPDXRef-app'],
      packages: [
        { SPDXID: 'SPDXRef-app', name: 'edge-agent', versionInfo: '1.0.0' },
        { SPDXID: 'SPDXRef-lib', name: 'parsekit', versionInfo: '2.4.0', supplier: 'Organization: Northwind' },
      ],
      relationships: [{ spdxElementId: 'SPDXRef-app', relationshipType: 'DEPENDS_ON', relatedSpdxElement: 'SPDXRef-lib' }],
    }),
  );
  assert.equal(sbom.components[0]?.supplier, 'Northwind');
  assert.deepEqual(pathTo(sbom.edges, sbom.rootRef, 'SPDXRef-lib'), ['SPDXRef-app', 'SPDXRef-lib']);
});

test('bad documents are refused', () => {
  for (const raw of ['{', '{}', '{"bomFormat":"CycloneDX","components":[{}]}']) assert.throws(() => parseSbom(raw), InvalidSbom);
});

test('versions compare by number, not text', () => {
  assert.ok(isBefore('2.4.1', '2.4.3'));
  assert.ok(isBefore('2.9.0', '2.10.0'));
  assert.ok(!isBefore('2.4.3', '2.4.3'));
});
