import type { Service } from './service';

const TOOLS = [
  {
    name: 'list_orders',
    description: 'List order intents in this demo session run log, oldest first. Read-only. Data is synthetic paper trading.',
    inputSchema: { type: 'object', properties: { status: { type: 'string', enum: ['pending', 'submitted', 'filled', 'dead_letter'] } }, additionalProperties: false },
    annotations: { readOnlyHint: true },
  },
  {
    name: 'get_order',
    description: 'Get one order with its idempotency key and every exchange attempt. Read-only.',
    inputSchema: { type: 'object', properties: { id: { type: 'string' } }, required: ['id'], additionalProperties: false },
    annotations: { readOnlyHint: true },
  },
  {
    name: 'reconcile_status',
    description: 'Platform ledger against simulated exchange balances, with unmatched fills. Read-only.',
    inputSchema: { type: 'object', properties: {}, additionalProperties: false },
    annotations: { readOnlyHint: true },
  },
];

type Rpc = { jsonrpc?: string; id?: unknown; method?: string; params?: Record<string, unknown> };

export async function handleMcp(svc: Service, sid: string, msg: Rpc): Promise<Record<string, unknown> | null> {
  const id = msg.id ?? null;
  const ok = (result: unknown) => ({ jsonrpc: '2.0', id, result });
  const err = (code: number, message: string) => ({ jsonrpc: '2.0', id, error: { code, message } });
  if (msg.id === undefined) return null;
  switch (msg.method) {
    case 'initialize':
      return ok({ protocolVersion: '2025-03-26', capabilities: { tools: {} }, serverInfo: { name: 'coinrule-demo-run-log', version: '1.0.0' } });
    case 'ping':
      return ok({});
    case 'tools/list':
      return ok({ tools: TOOLS });
    case 'tools/call': {
      const name = msg.params?.name;
      const args = (msg.params?.arguments ?? {}) as Record<string, unknown>;
      try {
        let data: unknown;
        if (name === 'list_orders') data = await svc.run(sid, () => svc.runlog(sid, typeof args.status === 'string' ? args.status : undefined));
        else if (name === 'get_order') data = await svc.run(sid, () => svc.getOrder(sid, String(args.id ?? '')));
        else if (name === 'reconcile_status') data = await svc.run(sid, () => svc.reconcile(sid));
        else return err(-32602, 'unknown tool');
        return ok({ content: [{ type: 'text', text: JSON.stringify(data) }] });
      } catch (e) {
        return ok({ isError: true, content: [{ type: 'text', text: (e as Error).message }] });
      }
    }
    default:
      return err(-32601, 'method not found');
  }
}
