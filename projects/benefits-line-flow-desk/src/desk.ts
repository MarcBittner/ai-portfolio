import { CLAIMS, type SystemState } from './claims.ts';
import { template } from './cfn.ts';
import { runCall } from './engine.ts';
import { EDITABLE, LABELS, TARGETS, branchTarget, draftFlow, liveFlow, rewire, type Flow } from './flow.ts';
import { metrics, seedRecords, toRecord, type ContactRecord } from './records.ts';
import { QUEUES, QUICK_CONNECTS, ROUTING_PROFILES, AGENTS } from './routing.ts';
import { runTests } from './tests-calls.ts';

export class Refused extends Error {}

export interface PhoneCall {
  phone: string;
  language: '1' | '2';
  choice: '1' | '2' | '';
  system: SystemState;
  open: boolean;
  flow: 'live' | 'draft';
}

export const DISPOSITIONS = ['Payment explained', 'Documents requested', 'Sent to adjudicator', 'Call back scheduled'];

export async function createDesk() {
  let versions: { version: number; flow: Flow }[] = [{ version: 7, flow: liveFlow() }];
  let draft = { version: 8, flow: draftFlow() };
  let records: ContactRecord[] = await seedRecords(liveFlow(), 7);
  const live = () => versions[versions.length - 1];

  const view = (f: Flow) =>
    f.Actions.map((a) => ({
      id: a.Identifier,
      label: LABELS[a.Identifier],
      type: a.Type,
      branches: [
        ...(a.Transitions.Conditions ?? []).map((c) => ({ on: c.Condition.Operands[0], to: LABELS[c.NextAction] })),
        ...(a.Transitions.Errors ?? []).filter((e) => e.ErrorType !== 'NoMatchingCondition').map((e) => ({ on: e.ErrorType === 'NoMatchingError' ? 'error' : e.ErrorType === 'QueueAtCapacity' ? 'queue full' : 'no key', to: LABELS[e.NextAction] })),
        ...(!a.Transitions.Conditions && a.Transitions.NextAction ? [{ on: 'next', to: LABELS[a.Transitions.NextAction] }] : []),
      ],
    }));

  return {
    state() {
      const published = live().version === draft.version;
      return {
        liveVersion: live().version,
        draftVersion: draft.version,
        published,
        canRollback: versions.length > 1,
        blocks: view(published ? live().flow : draft.flow),
        editable: EDITABLE.map((e) => ({ ...e, value: branchTarget(draft.flow, e.block, e.branch) })),
        targets: TARGETS.map((id) => ({ id, label: LABELS[id] })),
        callers: CLAIMS.map((c) => ({ phone: c.phone, name: c.name })),
        metrics: metrics(records),
        records: records.slice(-15).reverse(),
        dispositions: DISPOSITIONS,
        routing: { queues: QUEUES, profiles: ROUTING_PROFILES, agents: AGENTS, quickConnects: QUICK_CONNECTS },
      };
    },

    rewire(block: string, branch: 'error' | 'es', target: string) {
      if (live().version === draft.version) throw new Refused('that version is published; roll back to edit it');
      draft = { ...draft, flow: rewire(draft.flow, block, branch, target) };
    },

    test: () => runTests(draft.flow),

    async publish() {
      if (live().version === draft.version) throw new Refused('already published');
      const results = await runTests(draft.flow);
      const failed = results.filter((r) => !r.pass).length;
      if (failed) throw new Refused(`${failed} test calls fail, so version ${draft.version} stays out of production`);
      versions.push({ version: draft.version, flow: draft.flow });
    },

    rollback() {
      if (versions.length < 2) throw new Refused('there is no earlier version');
      versions.pop();
    },

    async call(input: PhoneCall) {
      const chosen = input.flow === 'draft' ? draft : live();
      const r = await runCall(chosen.flow, {
        phone: input.phone,
        keys: [input.language, input.choice].filter(Boolean),
        system: input.system,
        open: input.open,
      });
      const record = toRecord(r, records.length + 1, chosen.version, new Date());
      // Draft calls are test calls and never reach the production records.
      if (input.flow === 'live') records = [...records, record].slice(-500);
      return {
        outcome: r.outcome,
        heard: r.heard,
        path: r.path.map((id) => LABELS[id]),
        logs: r.logs,
        version: chosen.version,
        screenPop:
          r.outcome === 'queued'
            ? {
                contactId: record.contactId,
                recorded: input.flow === 'live',
                agent: record.agent,
                queue: QUEUES.find((q) => q.id === r.queueId)!.name,
                phone: input.phone,
                callerName: r.external.callerName ?? '',
                claimId: r.external.claimId ?? '',
                claimStatus: r.external.claimStatus ?? '',
                holdReason: r.external.holdReason ?? '',
                language: r.attributes.language,
                lookupFailed: r.logs.some((l) => l.level === 'ERROR'),
              }
            : null,
      };
    },

    wrap(contactId: string, disposition: string) {
      const record = records.find((r) => r.contactId === contactId);
      if (!record || !DISPOSITIONS.includes(disposition)) throw new Refused('unknown contact or wrap-up code');
      record.disposition = disposition;
    },

    cfn: () => template(live().flow, live().version),
  };
}
