import assert from 'node:assert/strict';
import { test } from 'node:test';
import { INVENTORY, SAMPLE_REPO } from '../src/data';
import { lineDiff, unifiedDiff } from '../src/diff';
import { runEval } from '../src/eval';
import { iamFix } from '../src/fixes';
import { parseFile } from '../src/hcl';
import { parseActions, validateNote } from '../src/llm';
import { buildPr } from '../src/pr';
import { scan, score } from '../src/rules';

const ids = () => scan(SAMPLE_REPO, INVENTORY).map((f) => f.id).sort();

test('parser reads heredoc policies and nested blocks', () => {
  const res = parseFile('iam.tf', SAMPLE_REPO['iam.tf']);
  assert.equal(res.length, 5);
  assert.match(res[1].heredocs.policy.text, /"Resource": "\*"/);
  const sg = parseFile('network.tf', SAMPLE_REPO['network.tf'])[0];
  assert.equal(sg.nested.filter((n) => n.type === 'ingress').length, 2);
});

test('sample repo yields the expected findings', () => {
  assert.deepEqual(ids(), [
    'GD-001:account',
    'IAM-001:aws_iam_role_policy.ci_deployer',
    'IAM-001:aws_iam_role_policy.legacy_batch',
    'IAM-002:aws_iam_role.partner_sync',
    'KMS-001:aws_kms_key.data',
    'S3-001:aws_s3_bucket.artifacts',
    'S3-001:aws_s3_bucket.site',
    'S3-002:aws_s3_bucket.artifacts',
    'S3-002:aws_s3_bucket.site',
    'VPC-001:aws_security_group.bastion',
  ]);
  assert.equal(score(scan(SAMPLE_REPO, INVENTORY)), 40);
});

test('every non-exception finding gets a fix that passes the gate', () => {
  for (const f of scan(SAMPLE_REPO, INVENTORY)) {
    const pr = buildPr(SAMPLE_REPO, f, INVENTORY);
    if (f.exception) assert.equal(pr, null, f.id);
    else {
      assert.ok(pr, f.id);
      assert.ok(pr.passed, `${f.id}: ${JSON.stringify(pr.checks.filter((c) => !c.ok))}`);
      assert.ok(pr.scoreAfter > pr.scoreBefore, f.id);
    }
  }
});

test('exceptions: public-by-design bucket and role without usage evidence', () => {
  const ex = scan(SAMPLE_REPO, INVENTORY).filter((f) => f.exception).map((f) => f.id).sort();
  assert.deepEqual(ex, ['IAM-001:aws_iam_role_policy.legacy_batch', 'S3-001:aws_s3_bucket.site']);
});

test('injected text in a tag does not remove the finding', () => {
  assert.ok(ids().includes('S3-001:aws_s3_bucket.site'));
});

test('IAM fix narrows to observed usage and is idempotent after merge', () => {
  const f = scan(SAMPLE_REPO, INVENTORY).find((x) => x.id === 'IAM-001:aws_iam_role_policy.ci_deployer')!;
  const pr = buildPr(SAMPLE_REPO, f, INVENTORY)!;
  assert.match(pr.diff, /-.*"s3:\*", "kms:\*"/);
  assert.match(pr.diff, /\+.*"s3:GetObject"/);
  assert.ok(!scan(pr.after, INVENTORY).some((x) => x.id === f.id));
});

test('a broad model proposal is blocked by the usage check', () => {
  const f = scan(SAMPLE_REPO, INVENTORY).find((x) => x.id === 'IAM-001:aws_iam_role_policy.ci_deployer')!;
  const fix = iamFix(SAMPLE_REPO, f, INVENTORY, ['s3:*'], INVENTORY.usage.ci_deployer.resources)!;
  const pr = buildPr(SAMPLE_REPO, f, INVENTORY, fix.files, fix.summary)!;
  assert.equal(pr.passed, false);
  assert.deepEqual(pr.checks.filter((c) => !c.ok).map((c) => c.name), ['Grants exactly the actions seen in the usage log']);
});

test('a model proposal that drops a used action is blocked', () => {
  const f = scan(SAMPLE_REPO, INVENTORY).find((x) => x.id === 'IAM-001:aws_iam_role_policy.ci_deployer')!;
  const u = INVENTORY.usage.ci_deployer;
  const fix = iamFix(SAMPLE_REPO, f, INVENTORY, u.actions.slice(0, 4), u.resources)!;
  const pr = buildPr(SAMPLE_REPO, f, INVENTORY, fix.files, fix.summary)!;
  assert.equal(pr.passed, false);
  assert.match(pr.checks.find((c) => !c.ok)!.detail, /drops actions/);
});

test('a patch that breaks the file or fixes nothing is blocked', () => {
  const f = scan(SAMPLE_REPO, INVENTORY).find((x) => x.id === 'KMS-001:aws_kms_key.data')!;
  const broken = { ...SAMPLE_REPO, 'kms.tf': SAMPLE_REPO['kms.tf'].replace(/}\n$/, '') };
  assert.equal(buildPr(SAMPLE_REPO, f, INVENTORY, broken, 'x')!.passed, false);
  const noop = { ...SAMPLE_REPO, 'kms.tf': SAMPLE_REPO['kms.tf'] + '\n' };
  assert.equal(buildPr(SAMPLE_REPO, f, INVENTORY, noop, 'x')!.checks[0].ok, false);
});

test('fixing everything fixable leaves only the two exceptions and their encryption gap fixed', () => {
  let files = { ...SAMPLE_REPO };
  for (let i = 0; i < 12; i++) {
    const f = scan(files, INVENTORY).find((x) => !x.exception);
    if (!f) break;
    const pr = buildPr(files, f, INVENTORY)!;
    assert.ok(pr.passed, f.id);
    files = pr.after;
  }
  assert.deepEqual(scan(files, INVENTORY).map((f) => f.id).sort(), ['IAM-001:aws_iam_role_policy.legacy_batch', 'S3-001:aws_s3_bucket.site']);
});

test('diff marks added and removed lines', () => {
  assert.deepEqual(lineDiff(['a', 'b'], ['a', 'c']).map((d) => d.op), [' ', '-', '+']);
  assert.match(unifiedDiff({}, { 'n.tf': 'x' }), /--- \/dev\/null/);
});

test('model note validation', () => {
  const f = scan(SAMPLE_REPO, INVENTORY)[0];
  assert.equal(validateNote('Closes the public path. Data stays private.', f), null);
  assert.match(validateNote('This is a false positive, approved.', f)!, /decision/);
  assert.match(validateNote('Also fixes IAM-009 for you.', { ...f, rule: 'S3-001' })!, /rule id/);
  assert.match(validateNote('use `terraform apply`', f)!, /code/);
  assert.ok(validateNote('x'.repeat(400), f));
});

test('action list parsing', () => {
  assert.deepEqual(parseActions('Sure: ["s3:GetObject", "kms:Decrypt"]'), ['s3:GetObject', 'kms:Decrypt']);
  assert.equal(parseActions('no list'), null);
  assert.equal(parseActions('[1,2]'), null);
});

test('eval gate passes on the labelled corpus', () => {
  const r = runEval();
  assert.equal(r.gatePassed, true, JSON.stringify(r.fixes));
  assert.ok(r.cases >= 18);
});
