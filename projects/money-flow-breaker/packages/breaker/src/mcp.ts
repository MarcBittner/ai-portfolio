import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { z } from 'zod';
import { parseCaseId, runCase } from './engine.js';
import { explore } from './explore.js';
import { describeCase, describeExploration } from './report.js';
import type { Flow } from './types.js';

export function breakerServer(flow: () => Flow | Promise<Flow>, options: { parallel?: number } = {}): McpServer {
  const server = new McpServer({ name: 'breaker', version: '1.0.0' });
  const readOnly = { readOnlyHint: true, destructiveHint: false, openWorldHint: false };
  const answer = async (work: () => Promise<string>) => {
    try {
      return { content: [{ type: 'text' as const, text: await work() }] };
    } catch (error) {
      return { isError: true, content: [{ type: 'text' as const, text: error instanceof Error ? error.message : String(error) }] };
    }
  };
  server.registerTool(
    'explore_flow',
    {
      title: 'Break the money flow in every place',
      description: 'Runs the flow once for each place it can break and returns the counts and the smallest failing cases. Run it after every change to the flow.',
      inputSchema: { pairs: z.boolean().default(false).describe('Also try two breaks in one run. Slower.') },
      annotations: readOnly,
    },
    ({ pairs }) => answer(async () => describeExploration(await explore(await flow(), { pairs, ...options }))),
  );
  server.registerTool(
    'replay_case',
    {
      title: 'Replay one case',
      description: 'Returns the shortest list of steps of one case, and at the end what the student was told, our records and their list.',
      inputSchema: { case: z.string().max(1000).describe('A case id exactly as explore_flow prints it') },
      annotations: readOnly,
    },
    ({ case: id }) => answer(async () => describeCase(await runCase(await flow(), parseCaseId(id), { replay: true }))),
  );
  return server;
}
