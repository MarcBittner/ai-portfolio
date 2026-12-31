export type Access = 'fiber' | 'wireless' | 'dsl';
export type EventId = 'install' | 'suspend' | 'upgrade';
export type StepId =
  | 'reserve' | 'access' | 'radius' | 'cpe' | 'verify' | 'billing' | 'notify'
  | 'disconnect' | 'pause';
export type DslMode = 'api' | 'technician' | 'adapter';

export interface Network {
  dslamHasApi: boolean;
  billingHasApi: boolean;
  wirelessSlow: boolean;
}

export interface Design {
  steps: StepId[];
  retry: boolean;
  rollback: boolean;
  dsl: DslMode;
}

export interface Subscriber {
  id: string;
  access: Access;
  quirk?: 'cpe-off' | 'port-taken' | 'live-session';
}

export interface Line {
  step: StepId;
  ok: boolean;
  note: string;
}

export type Verdict = 'done' | 'clean-stop' | 'waiting' | 'broken';

export interface Result {
  sub: Subscriber;
  verdict: Verdict;
  problem: string;
  log: Line[];
}

export interface Fix {
  label: string;
  why: string;
  design: Design;
}

export const STEP_NAMES: Record<StepId, string> = {
  reserve: 'Reserve port in inventory',
  access: 'Configure access equipment',
  radius: 'Set RADIUS profile',
  cpe: 'Activate customer router',
  verify: 'Test the line from our side',
  billing: 'Update billing',
  notify: 'Message the subscriber',
  disconnect: 'Drop the live session',
  pause: 'Pause equipment port',
};

export const PALETTE: Record<EventId, StepId[]> = {
  install: ['reserve', 'access', 'radius', 'cpe', 'verify', 'billing', 'notify'],
  suspend: ['radius', 'disconnect', 'verify', 'billing', 'notify'],
  upgrade: ['access', 'radius', 'disconnect', 'verify', 'billing', 'notify'],
};

export const EVENT_NAMES: Record<EventId, string> = {
  install: 'New install',
  suspend: 'Suspend for non-payment',
  upgrade: 'Speed upgrade',
};

/* The first draft, as a customer often describes it on a discovery call. */
export function draft(event: EventId): Design {
  const steps: Record<EventId, StepId[]> = {
    install: ['billing', 'reserve', 'access', 'radius', 'cpe', 'notify'],
    suspend: ['billing', 'radius', 'notify'],
    upgrade: ['billing', 'access', 'radius', 'notify'],
  };
  return { steps: [...steps[event]], retry: false, rollback: false, dsl: 'api' };
}

export const DISCOVERED: Network = { dslamHasApi: false, billingHasApi: true, wirelessSlow: true };

export const SUBSCRIBERS: Subscriber[] = [
  { id: 'S-101', access: 'fiber' },
  { id: 'S-102', access: 'fiber', quirk: 'cpe-off' },
  { id: 'S-103', access: 'fiber', quirk: 'live-session' },
  { id: 'S-104', access: 'fiber', quirk: 'port-taken' },
  { id: 'S-105', access: 'wireless' },
  { id: 'S-106', access: 'wireless', quirk: 'live-session' },
  { id: 'S-107', access: 'wireless', quirk: 'cpe-off' },
  { id: 'S-108', access: 'dsl' },
  { id: 'S-109', access: 'dsl', quirk: 'live-session' },
  { id: 'S-110', access: 'dsl', quirk: 'cpe-off' },
];

interface State {
  billed: boolean;
  held: boolean;
  configured: boolean;
  profile: boolean;
  dropped: boolean;
}

function attempt(step: StepId, sub: Subscriber, net: Network, d: Design, event: EventId): Line & { waits?: boolean } {
  const fail = (note: string) => ({ step, ok: false, note });
  const ok = (note: string) => ({ step, ok: true, note });
  if (step === 'reserve' && sub.quirk === 'port-taken') return fail('inventory says the port is already in use');
  if (step === 'access') {
    if (sub.access === 'dsl') {
      if (net.dslamHasApi) return ok('DSLAM API accepted the change');
      if (d.dsl === 'api') return fail('the old DSLAM has no API, the call goes nowhere');
      if (d.dsl === 'technician') return { step, ok: false, waits: true, note: 'work ticket opened for a technician' };
      return ok('command-line adapter wrote the port settings');
    }
    if (sub.access === 'wireless' && net.wirelessSlow) {
      return d.retry ? ok('controller timed out once, second try accepted') : fail('wireless controller timed out');
    }
    return ok(sub.access === 'fiber' ? 'OLT accepted the change' : 'wireless controller accepted the change');
  }
  if (step === 'cpe' && sub.quirk === 'cpe-off') return ok('activation queued (router did not answer)');
  if (step === 'verify' && event === 'install' && sub.quirk === 'cpe-off') return fail('no signal from the router');
  if (step === 'billing' && !net.billingHasApi) return ok('row added to tonight’s billing file');
  return ok('done');
}

export function runOne(event: EventId, d: Design, net: Network, sub: Subscriber): Result {
  const log: Line[] = [];
  const s: State = { billed: false, held: false, configured: false, profile: false, dropped: false };
  let stopped: (Line & { waits?: boolean }) | undefined;
  let tested = false;
  for (const step of d.steps) {
    const line = attempt(step, sub, net, d, event);
    log.push({ step, ok: line.ok, note: line.note });
    if (!line.ok) {
      stopped = line;
      break;
    }
    if (step === 'billing') s.billed = true;
    if (step === 'reserve') s.held = true;
    if (step === 'access') s.configured = true;
    if (step === 'radius') s.profile = true;
    if (step === 'disconnect') s.dropped = true;
    if (step === 'verify') tested = true;
  }
  if (stopped && !d.rollback) {
    for (const done of [...log].reverse().filter((l) => l.ok && l.step !== 'notify' && l.step !== 'verify')) {
      log.push({ step: done.step, ok: true, note: 'undone' });
    }
    s.billed = s.held = s.configured = s.profile = false;
  }
  const res = (verdict: Verdict, problem: string): Result => ({ sub, verdict, problem, log });
  if (stopped) {
    if (s.billed) return res('broken', event === 'install' ? 'billed but has no service' : 'billing changed, the line did not');
    if (s.held || s.configured || s.profile) return res('broken', 'half set up: port or profile left behind');
    if (stopped.waits) return res('waiting', 'waits for a technician, nothing billed');
    return res('clean-stop', 'stopped, nothing left behind');
  }
  if (event === 'install') {
    if (!s.configured || !s.profile) return res('broken', 'finished without the line being configured');
    if (sub.quirk === 'cpe-off') return res('broken', s.billed ? 'billed but has no service' : 'marked active but the line is dead');
    if (!tested) return res('broken', 'never tested: nobody knows it works');
    if (!s.billed) return res('broken', 'has service but is not billed');
  } else if (event === 'suspend') {
    if (!s.profile) return res('broken', 'still online: RADIUS never changed');
    if (sub.quirk === 'live-session' && !s.dropped) return res('broken', 'still online: the open session was not dropped');
    if (!tested) return res('broken', 'never tested: nobody knows it is off');
    if (!s.billed) return res('broken', 'offline but still charged in full');
  } else {
    if (!s.configured || !s.profile) return res('broken', 'pays for a speed the line does not give');
    if (sub.quirk === 'live-session' && !s.dropped) return res('broken', 'old speed until the session restarts');
    if (!tested) return res('broken', 'never tested: nobody knows the new speed works');
    if (!s.billed) return res('broken', 'faster line at the old price');
  }
  return res('done', 'finished and tested');
}

export function run(event: EventId, d: Design, net: Network): Result[] {
  return SUBSCRIBERS.map((sub) => runOne(event, d, net, sub));
}

export function broken(results: Result[]): number {
  return results.filter((r) => r.verdict === 'broken').length;
}

function insertBefore(steps: StepId[], step: StepId, before: StepId): StepId[] {
  const rest = steps.filter((x) => x !== step);
  const i = rest.indexOf(before);
  rest.splice(i < 0 ? rest.length : i, 0, step);
  return rest;
}

/* One change at a time, so the person can see what each one buys. */
export function nextFix(event: EventId, d: Design, net: Network): Fix | null {
  const missing = PALETTE[event].find((s) => !d.steps.includes(s));
  if (missing) {
    const order = PALETTE[event];
    const after = order.slice(order.indexOf(missing) + 1).find((s) => d.steps.includes(s));
    return {
      label: `Add the step “${STEP_NAMES[missing]}”`,
      why: 'Without it the workflow reports success for work it never did or never checked.',
      design: { ...d, steps: after ? insertBefore(d.steps, missing, after) : [...d.steps, missing] },
    };
  }
  const want = PALETTE[event];
  if (want.some((s, i) => d.steps[i] !== s)) {
    return {
      label: 'Put the steps in a safe order',
      why: 'Change the network first, test it, and only then touch money and message the subscriber.',
      design: { ...d, steps: [...want] },
    };
  }
  if (!net.dslamHasApi && d.dsl === 'api' && d.steps.includes('access')) {
    return {
      label: 'Send old DSL lines through a command-line adapter',
      why: 'Discovery found a DSLAM without an API. The adapter is a piece of engineering to ask for.',
      design: { ...d, dsl: 'adapter' },
    };
  }
  if (net.wirelessSlow && !d.retry && d.steps.includes('access')) {
    return { label: 'Retry when equipment times out', why: 'The wireless controller often misses the first call.', design: { ...d, retry: true } };
  }
  if (!d.rollback) {
    return { label: 'Undo earlier steps on failure', why: 'A stopped run must not leave a held port or an open profile behind.', design: { ...d, rollback: true } };
  }
  return null;
}

export function toTypeScript(event: EventId, d: Design): string {
  const calls = d.steps.map((s) => {
    const opts: string[] = [];
    if (s === 'access' && d.retry) opts.push('retry: { times: 2, afterSeconds: 30 }');
    if (s === 'access' && d.dsl !== 'api') opts.push(`dsl: '${d.dsl}'`);
    return `  await step.${s}(subscriber${opts.length ? `, { ${opts.join(', ')} }` : ''});`;
  });
  return [
    `// ${EVENT_NAMES[event]} (sketch of the workflow you built)`,
    `export const ${event} = workflow({ undoOnFailure: ${d.rollback} }, async (step, subscriber: Subscriber) => {`,
    ...calls,
    '});',
  ].join('\n');
}

export function handover(event: EventId, d: Design, net: Network): string {
  const results = run(event, d, net);
  const out = [`# ${EVENT_NAMES[event]}: requirements for engineering`, '', 'Made-up sample network.', '', '## Automations to build'];
  if (d.steps.includes('access')) {
    out.push('- Fiber: configure the OLT through its API.', '- Fixed wireless: configure through the controller API.');
    if (net.dslamHasApi) out.push('- DSL: configure the DSLAM through its API.');
    else if (d.dsl === 'adapter') out.push('- DSL: command-line adapter for the DSLAM (no API). Must read the port back after writing.');
    else if (d.dsl === 'technician') out.push('- DSL: open a technician ticket and resume the workflow when it closes.');
    else out.push('- DSL: OPEN, the design calls an API that does not exist.');
    if (d.retry) out.push('- Retry equipment calls twice, 30 seconds apart. Calls must be safe to repeat.');
  }
  if (d.steps.includes('billing')) {
    out.push(net.billingHasApi ? '- Billing: update through the billing API.' : '- Billing: write to the nightly file and reconcile the next morning.');
  }
  if (d.rollback) out.push('- Every step that changes something needs a matching undo.');
  out.push('', '## Step order', ...d.steps.map((s, i) => `${i + 1}. ${STEP_NAMES[s]}`), '', '## Open risks on the sample run');
  const bad = results.filter((r) => r.verdict === 'broken' || r.verdict === 'waiting');
  out.push(...(bad.length ? bad.map((r) => `- ${r.sub.id} (${r.sub.access}): ${r.problem}`) : ['- None.']));
  return out.join('\n');
}
