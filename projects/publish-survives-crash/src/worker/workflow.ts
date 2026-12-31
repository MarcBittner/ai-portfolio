import { proxyActivities } from '@temporalio/workflow';
import type * as activities from './activities.js';

export type Input = { visitor: string; runId: string };

const { build, changeDatabase, startPreview, checkPreview, switchVisitors } = proxyActivities<typeof activities>({
  startToCloseTimeout: '60s',
  heartbeatTimeout: '5s',
  retry: { initialInterval: '1s', backoffCoefficient: 1, maximumAttempts: 40 },
});

export async function publish(input: Input): Promise<'published' | 'rejected'> {
  await build(input);
  await changeDatabase(input);
  await startPreview(input);
  const check = await checkPreview(input);
  if (!check.passed) return 'rejected';
  await switchVisitors(input);
  return 'published';
}
