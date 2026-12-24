import { parseArgs } from 'node:util';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { parseCaseId, runCase } from './engine.js';
import { explore, isWrong } from './explore.js';
import { loadFlow } from './load.js';
import { breakerServer } from './mcp.js';
import { describeCase, describeExploration } from './report.js';

const HELP = `breaker my.flow.ts                 break it in every place, one break at a time
breaker my.flow.ts --pairs         also two breaks in one run
breaker my.flow.ts --case "<id>"   play one case step by step
breaker mcp my.flow.ts             serve explore_flow and replay_case over stdio

--parallel <n>   runs at the same time (default 4)
--part <i>/<n>   try only this share of the pairs, to spread them over machines
--json           print the result as JSON
Exit code: 0 when nothing goes wrong, 1 when a case fails, 2 when the flow cannot be run.`;

async function main(): Promise<number> {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      pairs: { type: 'boolean', default: false },
      json: { type: 'boolean', default: false },
      help: { type: 'boolean', short: 'h', default: false },
      case: { type: 'string' },
      parallel: { type: 'string', default: '4' },
      part: { type: 'string', default: '1/1' },
    },
  });
  const serve = positionals[0] === 'mcp';
  const file = positionals[serve ? 1 : 0];
  if (values.help || !file) {
    console.log(HELP);
    return values.help ? 0 : 2;
  }
  const parallel = Number(values.parallel);
  if (!Number.isInteger(parallel) || parallel < 1) throw new Error('--parallel needs a whole number, 1 or more.');

  const part = /^([1-9]\d*)\/([1-9]\d*)$/.exec(values.part);
  if (!part || Number(part[1]) > Number(part[2])) throw new Error('--part needs a share such as 1/3.');

  if (serve) {
    // The flow is loaded for each call, so an agent always checks the code it just wrote.
    const server = breakerServer(() => loadFlow(file), { parallel });
    await server.connect(new StdioServerTransport());
    return new Promise<number>((resolve) => (server.server.onclose = () => resolve(0)));
  }
  const flow = await loadFlow(file);
  if (values.case) {
    const r = await runCase(flow, parseCaseId(values.case), { replay: true });
    console.log(values.json ? JSON.stringify(r, null, 2) : describeCase(r));
    if (!r.reached) console.error('This run never reached the place of the break.');
    return r.reached ? Number(isWrong(r.verdict)) : 2;
  }
  let shown = 0;
  const result = await explore(flow, {
    pairs: values.pairs,
    parallel,
    part: { index: Number(part[1]) - 1, of: Number(part[2]) },
    onProgress: (p) => {
      if (!process.stderr.isTTY || (Date.now() - shown < 200 && p.done < p.total)) return;
      shown = Date.now();
      process.stderr.write(`\r${p.done} of ${p.total}, ${p.wrong} wrong, ${Math.round(p.runsPerSecond)} runs per second   ${p.done === p.total ? '\n' : ''}`);
    },
  });
  if (values.json) console.log(JSON.stringify(result, null, 2));
  else {
    console.log(describeExploration(result));
    const first = result.noBreak.find((c) => isWrong(c.verdict)) ?? [...result.smallest].sort((a, b) => a.breaks.length - b.breaks.length)[0];
    if (first) console.log(`\n${describeCase(await runCase(flow, parseCaseId(first.id), { replay: true }))}`);
  }
  return Number([...result.noBreak, ...result.smallest].some((c) => isWrong(c.verdict)));
}

main().then(
  // A pipe takes long output in pieces. Leaving before the last one would cut the JSON off.
  (code) => process.stdout.write('', () => process.exit(code)),
  (error: unknown) => {
    console.error(error instanceof Error ? error.message : error);
    process.exit(2);
  },
);
