// Amazon Connect flow language, the JSON a contact flow exports and imports.
export interface Action {
  Identifier: string;
  Type: string;
  Parameters: Record<string, any>;
  Transitions: {
    NextAction?: string;
    Conditions?: { NextAction: string; Condition: { Operator: 'Equals'; Operands: string[] } }[];
    Errors?: { NextAction: string; ErrorType: string }[];
  };
}

export interface Flow {
  Version: '2019-10-30';
  StartAction: string;
  Actions: Action[];
}

export const LABELS: Record<string, string> = {
  language: 'Choose a language',
  'set-en': 'Set language: English',
  'set-es': 'Set language: Spanish',
  hours: 'Check office hours',
  closed: 'Say: office is closed',
  menu: 'Main menu',
  lookup: 'Look up claim (AWS Lambda)',
  result: 'Check claim status',
  'say-payment': 'Say payment amount and date',
  'say-hold': 'Say why payment is on hold',
  'pick-queue': 'Check caller language',
  'queue-en': 'Set queue: Claims English',
  'queue-es': 'Set queue: Claims Español',
  transfer: 'Transfer to queue',
  callback: 'Say: queue full, we will call back',
  end: 'End the call',
};

export const LAMBDA_ARN = 'arn:aws:lambda:us-east-1:111122223333:function:claim-lookup';

const say = (id: string, text: string, next: string): Action => ({
  Identifier: id,
  Type: 'MessageParticipant',
  Parameters: { Text: text },
  Transitions: { NextAction: next, Errors: [{ NextAction: next, ErrorType: 'NoMatchingError' }] },
});
const when = (value: string, next: string) => ({ NextAction: next, Condition: { Operator: 'Equals' as const, Operands: [value] } });

function baseFlow(withHoldMessage: boolean, onLookupError: string, spanishGoesTo: string): Flow {
  const actions: Action[] = [
    {
      Identifier: 'language', Type: 'GetParticipantInput',
      Parameters: { Text: 'For English, press 1. Para español, oprima 2.', StoreInput: 'False', InputTimeLimitSeconds: '5' },
      Transitions: {
        NextAction: 'set-en',
        Conditions: [when('1', 'set-en'), when('2', 'set-es')],
        Errors: [{ NextAction: 'set-en', ErrorType: 'InputTimeLimitExceeded' }, { NextAction: 'set-en', ErrorType: 'NoMatchingCondition' }],
      },
    },
    { Identifier: 'set-en', Type: 'UpdateContactAttributes', Parameters: { Attributes: { language: 'en' } }, Transitions: { NextAction: 'hours' } },
    { Identifier: 'set-es', Type: 'UpdateContactAttributes', Parameters: { Attributes: { language: 'es' } }, Transitions: { NextAction: 'hours' } },
    {
      Identifier: 'hours', Type: 'CheckHoursOfOperation', Parameters: {},
      Transitions: { NextAction: 'closed', Conditions: [when('True', 'menu'), when('False', 'closed')], Errors: [{ NextAction: 'menu', ErrorType: 'NoMatchingError' }] },
    },
    say('closed', 'Our office is closed. Please call Monday to Friday, 8 to 5.', 'end'),
    {
      Identifier: 'menu', Type: 'GetParticipantInput',
      Parameters: { Text: 'To hear your payment status, press 1. To speak with a person, press 2.', StoreInput: 'False', InputTimeLimitSeconds: '5' },
      Transitions: {
        NextAction: 'pick-queue',
        Conditions: [when('1', 'lookup'), when('2', 'pick-queue')],
        Errors: [{ NextAction: 'pick-queue', ErrorType: 'InputTimeLimitExceeded' }, { NextAction: 'pick-queue', ErrorType: 'NoMatchingCondition' }],
      },
    },
    {
      Identifier: 'lookup', Type: 'InvokeLambdaFunction', Parameters: { LambdaFunctionARN: LAMBDA_ARN, InvocationTimeLimitSeconds: '8' },
      Transitions: { NextAction: 'result', Errors: [{ NextAction: onLookupError, ErrorType: 'NoMatchingError' }] },
    },
    {
      Identifier: 'result', Type: 'Compare', Parameters: { ComparisonValue: '$.External.claimStatus' },
      Transitions: {
        NextAction: 'pick-queue',
        Conditions: [when('paid', 'say-payment'), when('scheduled', 'say-payment'), when('on_hold', withHoldMessage ? 'say-hold' : 'pick-queue')],
        Errors: [{ NextAction: 'pick-queue', ErrorType: 'NoMatchingCondition' }],
      },
    },
    say('say-payment', '$.External.paymentMessage', 'end'),
    ...(withHoldMessage ? [say('say-hold', '$.External.paymentMessage', 'pick-queue')] : []),
    {
      Identifier: 'pick-queue', Type: 'Compare', Parameters: { ComparisonValue: '$.Attributes.language' },
      Transitions: { NextAction: 'queue-en', Conditions: [when('es', spanishGoesTo)], Errors: [{ NextAction: 'queue-en', ErrorType: 'NoMatchingCondition' }] },
    },
    { Identifier: 'queue-en', Type: 'UpdateContactTargetQueue', Parameters: { QueueId: 'claims-en' }, Transitions: { NextAction: 'transfer', Errors: [{ NextAction: 'callback', ErrorType: 'NoMatchingError' }] } },
    { Identifier: 'queue-es', Type: 'UpdateContactTargetQueue', Parameters: { QueueId: 'claims-es' }, Transitions: { NextAction: 'transfer', Errors: [{ NextAction: 'callback', ErrorType: 'NoMatchingError' }] } },
    {
      Identifier: 'transfer', Type: 'TransferContactToQueue', Parameters: {},
      Transitions: { NextAction: 'end', Errors: [{ NextAction: 'callback', ErrorType: 'QueueAtCapacity' }, { NextAction: 'callback', ErrorType: 'NoMatchingError' }] },
    },
    say('callback', 'All lines are full. We will call you back today.', 'end'),
    { Identifier: 'end', Type: 'DisconnectParticipant', Parameters: {}, Transitions: {} },
  ];
  return { Version: '2019-10-30', StartAction: 'language', Actions: actions };
}

export const liveFlow = (): Flow => baseFlow(false, 'pick-queue', 'queue-es');
/** The waiting change adds the hold message and carries two wiring mistakes. */
export const draftFlow = (): Flow => baseFlow(true, 'end', 'queue-en');

/** Branches a flow designer can rewire from the screen. */
export const EDITABLE = [
  { block: 'lookup', branch: 'error', label: 'If the Lambda fails or times out, go to' },
  { block: 'pick-queue', branch: 'es', label: 'If the caller chose Spanish, go to' },
] as const;

export const TARGETS = ['end', 'pick-queue', 'queue-en', 'queue-es', 'callback'];

export function branchTarget(flow: Flow, block: string, branch: 'error' | 'es'): string {
  const t = flow.Actions.find((a) => a.Identifier === block)!.Transitions;
  return branch === 'error' ? t.Errors![0].NextAction : t.Conditions![0].NextAction;
}

export function rewire(flow: Flow, block: string, branch: 'error' | 'es', target: string): Flow {
  if (!EDITABLE.some((e) => e.block === block && e.branch === branch) || !TARGETS.includes(target)) throw new Error('that branch cannot be changed');
  const copy: Flow = structuredClone(flow);
  const t = copy.Actions.find((a) => a.Identifier === block)!.Transitions;
  if (branch === 'error') t.Errors![0].NextAction = target;
  else t.Conditions![0].NextAction = target;
  return copy;
}
