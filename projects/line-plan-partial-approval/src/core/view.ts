// What the page receives. Shared by the server and the page.
import type { Kind, Line, Role, UndoPreview } from './ledger';
import type { Figures } from './types';

export type SetName = 'build' | 'aside';

export interface ChangeView {
  id: number;
  item: number;
  name: string;
  field: 'Price' | 'Fabric' | 'Delivery month';
  from: string;
  to: string;
  reason: string;
  state: 'ok' | 'needs' | 'blocked' | 'yes' | 'no' | 'undone';
  /** Item numbers this change only works together with. */
  with: number[];
  why: string;
  /** The season's figures if this change, with those it needs, were taken now. */
  then: Figures | null;
}

export interface ItemView {
  n: number;
  name: string;
  group: string;
  price: number;
  cost: number;
  fabric: string;
  month: number;
  pieces: number;
  locked: boolean;
  note: string;
  version: number;
  fabricChoices: string[];
}

export interface State {
  role: Role;
  sample: boolean;
  sampleFigures: Figures;
  figures: Figures;
  items: ItemView[];
  request: null | { id: number; text: string; kind: Kind; say: string; changes: ChangeView[]; undone: boolean; toolCalls: number; cost: number; withSentence: boolean };
  undo: null | (Omit<UndoPreview, 'back'> & { back: string[] });
  record: Line[];
  months: readonly string[];
  priceSteps: number[];
  mill: number;
}

export interface Side {
  right: boolean;
  failures: string[];
  toolCalls: number;
  cost: number;
  say: string;
  proposals: string[];
  steps: { call: string; result: string }[][];
}

export interface SetSummary {
  set: SetName;
  count: number;
  without: { right: number; toolCalls: number; cost: number };
  with: { right: number; toolCalls: number; cost: number };
  mended: string[];
  broke: string[];
  verdict: string;
}

export interface Evals {
  price: { input: number; output: number; source: string; read: string };
  rows: { id: string; set: SetName; ask: string; without: Side; with: Side }[];
  sets: SetSummary[];
}

export const READY = ['b01', 'b02', 'b03'];
