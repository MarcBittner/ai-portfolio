import type { Row } from './compare.js';

/** What the person waiting for the money can read right now. */
export interface Told {
  text: string;
  /** The reference these words vouch for ("paid", "yours"), or null while they promise nothing. */
  done: string | null;
}

export interface Question {
  key: string;
  who: string;
  title: string;
  facts: string[];
  actions: { id: string; label: string }[];
}

export interface View {
  told: Told;
  ours: Row[];
  theirs: Row[];
  questions: Question[];
  finished: boolean;
}

export type Verdict = 'fine' | 'twice' | 'lost' | 'false "done"' | 'stuck' | 'asks a person';
export type Fault = Exclude<Verdict, 'fine' | 'asks a person'>;
export interface Problem {
  verdict: Fault;
  says: string;
  /** The references this is about. The report stops where they stop changing. */
  about?: string[];
}

/** One running process: a worker, the page, or the receiver of messages. A break ends or stops it. */
export interface Process {
  readonly id: string;
  now(): Date;
  /** An outside call. The name is "row/step". */
  call<T>(name: string, send: () => T | Promise<T>): Promise<T>;
  /** A commit. For a transaction that is still open, use `saving` as its last line and `saved` after it. */
  commit<T>(name: string, save: () => T | Promise<T>): Promise<T>;
  saving(name: string): Promise<void>;
  saved(name: string): Promise<void>;
  note(text: string): void;
}

export interface Click {
  name: string;
  at: Date;
  /** A moment at which the same click must still be refused. */
  tooEarly?: Date;
  /** Return false for "not yet": the person comes back a day later. */
  do(page: Process): Promise<boolean | void>;
}

export interface World {
  /** One pass of a worker: take one job and do it. False when there was nothing to do. */
  work(worker: Process): Promise<boolean>;
  /** When the next job is due, or null. */
  due(): Date | null | Promise<Date | null>;
  view(): View | Promise<View>;
  clicks?: Click[];
  /** A message from outside. Return false for "not now": it is sent again an hour later. */
  receive?(process: Process, payload: unknown): Promise<boolean | void>;
  /** Cheap subset of `view`, read after every commit. */
  glance?(): Promise<Pick<View, 'told' | 'theirs'>>;
  /** What must hold at the end, beyond the checks every flow gets. */
  rules?(): Promise<Problem[]> | Problem[];
  /** The process died or lost its turn: end its connections the way a dead process does. */
  drop?(process: Process): Promise<void>;
  /** A person answers a question: "question key=action id". */
  answer?(page: Process, answer: string): Promise<void>;
  close?(): Promise<void>;
}

/** What a flow and its stand-in companies get from the breaker. */
export interface Env {
  scenario: string;
  now(): Date;
  /** A company sends a message. Messages with the same `about` can overtake each other. */
  send(message: { name: string; about: string; at: Date; payload: unknown }): void;
  /** True when, in this run, the company takes back what it accepted. */
  refusesLater(name: string): boolean;
}

export interface Flow {
  name: string;
  scenarios?: string[];
  rows?: { id: string; title: string }[];
  start?: Date;
  open(env: Env): World | Promise<World>;
}

export const defineFlow = (flow: Flow): Flow => flow;

// The command loads a flow file with its own copy of this package, so a plain instanceof in that flow would miss our error.
const NO_ANSWER = Symbol.for('money-flow-breaker.no-answer');

/** The other side did not answer in time. Whether it did the work is unknown. */
export class NoAnswer extends Error {
  readonly [NO_ANSWER] = true;
  constructor(name: string) {
    super(`no answer: ${name}`);
    this.name = 'NoAnswer';
  }
  static override [Symbol.hasInstance](value: unknown): boolean {
    return typeof value === 'object' && value !== null && NO_ANSWER in value;
  }
}

export const KINDS = {
  call: [
    'crash before the call',
    'crash after the call',
    'request lost',
    'reply lost',
    'slow worker before the call',
    'slow worker after the call',
    'restart after three days',
  ],
  commit: ['crash before the save', 'crash after the save'],
  message: ['message twice', 'message late', 'wrong order', 'message never comes'],
  click: ['second click', 'click too early'],
  outcome: ['refused later'],
} as const;
export type PointType = keyof typeof KINDS;
export type Kind = (typeof KINDS)[PointType][number];
export const ALL_KINDS: Kind[] = Object.values(KINDS).flat();

/** A place where a run can break, found by recording a run. */
export interface Point {
  type: PointType;
  name: string;
  nth: number;
  about?: string;
  /** A later message about the same thing exists, so this one can be overtaken. */
  overtakable?: boolean;
  hasTooEarly?: boolean;
}

export interface Break {
  point: string;
  nth: number;
  kind: Kind;
}

export interface Frame {
  at: string;
  who: string;
  text: string;
  broke: boolean;
  /** Routine steps that the short report leaves out. */
  routine?: boolean;
  view?: View;
}

export interface CaseResult {
  id: string;
  scenario: string;
  breaks: Break[];
  verdict: Verdict;
  problems: Problem[];
  /** False when a break never happened because the run did not reach its place. */
  reached: boolean;
}

export interface RunResult extends CaseResult {
  points: Point[];
  frames: Frame[];
  end: View;
}
