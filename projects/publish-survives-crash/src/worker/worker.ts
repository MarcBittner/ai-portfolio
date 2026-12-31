import { NativeConnection, Runtime, Worker, DefaultLogger } from '@temporalio/worker';
import { fileURLToPath } from 'node:url';
import * as activities from './activities.js';

const taskQueue = process.argv[2];
if (!taskQueue) throw new Error('usage: worker <task queue>');

Runtime.install({ logger: new DefaultLogger('WARN') });
const connection = await NativeConnection.connect({ address: process.env.TEMPORAL_ADDRESS ?? '127.0.0.1:7233' });
const worker = await Worker.create({
  connection,
  taskQueue,
  workflowBundle: { codePath: fileURLToPath(new URL('../workflow-bundle.js', import.meta.url)) },
  activities,
  // No sticky cache: a restarted worker takes over at once, replaying from the history.
  maxCachedWorkflows: 0,
  maxConcurrentActivityTaskExecutions: 2,
  maxConcurrentWorkflowTaskExecutions: 2,
  maxConcurrentActivityTaskPolls: 1,
  maxConcurrentWorkflowTaskPolls: 2,
  maxHeartbeatThrottleInterval: '300ms',
});
process.send?.('ready');
await worker.run();
