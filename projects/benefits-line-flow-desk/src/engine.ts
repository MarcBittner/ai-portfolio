import type { ConnectContactFlowEvent } from 'aws-lambda';
import type { SystemState } from './claims.ts';
import type { Flow } from './flow.ts';
import { makeHandler, type LambdaLog } from './lambda.ts';
import { QUEUES } from './routing.ts';

export interface Caller {
  phone: string;
  keys: string[];
  system: SystemState;
  open: boolean;
}

export type Outcome = 'self_service' | 'queued' | 'closed' | 'callback' | 'dropped';

export interface CallResult {
  outcome: Outcome;
  queueId?: string;
  attributes: Record<string, string>;
  external: Record<string, string>;
  path: string[];
  heard: string[];
  logs: LambdaLog[];
}

export async function runCall(flow: Flow, caller: Caller): Promise<CallResult> {
  const attributes: Record<string, string> = {};
  let external: Record<string, string> = {};
  const path: string[] = [];
  const heard: string[] = [];
  const logs: LambdaLog[] = [];
  const keys = [...caller.keys];
  let queueId: string | undefined;
  let next: string | undefined = flow.StartAction;
  let outcome: Outcome | undefined;

  const resolve = (v: string) =>
    v.startsWith('$.External.') ? external[v.slice(11)] ?? '' : v.startsWith('$.Attributes.') ? attributes[v.slice(13)] ?? '' : v;

  for (let step = 0; next && step < 40; step++) {
    const action = flow.Actions.find((a) => a.Identifier === next);
    if (!action) break;
    path.push(action.Identifier);
    const t: Flow['Actions'][number]['Transitions'] = action.Transitions;
    const match = (value: string) => t.Conditions?.find((c) => c.Condition.Operands.includes(value))?.NextAction;
    const onError = (type: string) => (t.Errors?.find((e) => e.ErrorType === type) ?? t.Errors?.find((e) => e.ErrorType === 'NoMatchingError'))?.NextAction;
    next = t.NextAction;

    switch (action.Type) {
      case 'MessageParticipant':
        heard.push(resolve(action.Parameters.Text));
        if (action.Identifier === 'closed') outcome = 'closed';
        if (action.Identifier === 'callback') outcome = 'callback';
        if (action.Identifier === 'say-payment') outcome = 'self_service';
        break;
      case 'GetParticipantInput': {
        heard.push(action.Parameters.Text);
        const key = keys.shift() ?? '';
        next = key ? match(key) ?? onError('NoMatchingCondition') : onError('InputTimeLimitExceeded');
        break;
      }
      case 'UpdateContactAttributes':
        Object.assign(attributes, action.Parameters.Attributes);
        break;
      case 'CheckHoursOfOperation':
        next = match(caller.open ? 'True' : 'False');
        break;
      case 'InvokeLambdaFunction': {
        const event = {
          Name: 'ContactFlowEvent',
          Details: {
            ContactData: { Attributes: { ...attributes }, CustomerEndpoint: { Address: caller.phone, Type: 'TELEPHONE_NUMBER' }, Channel: 'VOICE' },
            Parameters: {},
          },
        } as unknown as ConnectContactFlowEvent;
        try {
          const out = await makeHandler(caller.system, (l) => logs.push(l))(event);
          external = out as Record<string, string>;
          if (external.claimId) attributes.claimId = external.claimId;
        } catch (err) {
          logs.push({ level: 'ERROR', message: (err as Error).message });
          next = onError('NoMatchingError');
        }
        break;
      }
      case 'Compare':
        next = match(resolve(action.Parameters.ComparisonValue)) ?? onError('NoMatchingCondition');
        break;
      case 'UpdateContactTargetQueue':
        queueId = action.Parameters.QueueId;
        break;
      case 'TransferContactToQueue':
        if (QUEUES.some((q) => q.id === queueId)) {
          outcome = 'queued';
          next = undefined;
        } else next = onError('NoMatchingError');
        break;
      case 'DisconnectParticipant':
        next = undefined;
        break;
    }
  }

  // A call that ends without an answer, a queue or a closed notice was cut off.
  return { outcome: outcome ?? 'dropped', queueId, attributes, external, path, heard, logs };
}
