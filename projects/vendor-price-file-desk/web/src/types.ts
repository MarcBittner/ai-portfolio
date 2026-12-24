export type Basis = "carton" | "each";

export interface Column {
  name: string;
  rows: number;
  same: number;
  median: string;
  sales30_gap: string | null;
  up: number;
  down: number;
}

export interface CartonGroup {
  size: string;
  rows: number;
  per_carton: number;
  each: number;
  recommended: Basis;
  example: string;
}

interface QuestionBase {
  open: boolean;
  by: "" | "you" | "last file";
}
export interface CostQuestion extends QuestionBase {
  id: "cost";
  answer: string;
  recommended: string;
  columns: Column[];
  examples: Record<string, string>[];
  saved: string;
  singles: boolean;
}
export interface CartonQuestion extends QuestionBase {
  id: "carton";
  answer: Record<string, Basis>;
  recommended: Record<string, Basis>;
  cartons: CartonGroup[];
}
export interface MissingQuestion extends QuestionBase {
  id: "missing";
  answer: "stop" | "keep";
  collections: string[];
  named: number;
  unexplained: number;
  still_listed: string[];
}
export type Question = CostQuestion | CartonQuestion | MissingQuestion;

export interface Steps {
  file_cost: string;
  carton: number;
  cost: string;
  freight: string;
  landed: string;
  markup: string;
  marked: string;
  map: string | null;
  list: string;
  sale: number;
  after_sale: string;
  price: string;
  margin: string;
}

export type State = "hold" | "stop" | "change" | "missing" | "new" | "same";

export interface Row {
  line: number;
  sku: string;
  file_sku: string;
  name: string;
  collection: string;
  state: State;
  reason: string;
  note: string;
  old_cost: string | null;
  cost: string | null;
  old_price: string | null;
  price: string | null;
  map: string | null;
  units30: number;
  typed: boolean;
  steps: Steps | null;
}

export interface Summary {
  up: number;
  down: number;
  cost_only: number;
  same: number;
  held: number;
  missing: number;
  stop: number;
  new: number;
  repaired: number;
  writes: number;
  margin30_loaded: string;
  margin30_waiting: string;
}

export interface Claim {
  collection: string;
  quote: string;
}
export interface EmailReading {
  claims: Claim[];
  ended: string[];
  carton_quote: string;
  source: "model" | "rules";
  note: string;
  thrown: string[];
}

export interface Check {
  version: number;
  ready: boolean;
  header_line: number;
  sku_column: string;
  carton_column: string;
  map_column: string;
  typical: string;
  questions: Question[];
  rows: Row[];
  summary: Summary;
  ask_vendor: string;
  email: EmailReading;
}

export interface Load {
  id: number;
  vendor: string;
  file_id: string;
  file_name: string;
  at: string;
  prices: number;
  costs: number;
  stopped: number;
  held: number;
}
export interface Vendor {
  key: string;
  name: string;
  version: number;
  skus: number;
  loaded: string[];
  last_load: Load | null;
}
export interface SampleFile {
  id: string;
  vendor: string;
  label: string;
  file_name: string;
  lines: number;
  email: string;
}
export interface Desk {
  vendors: Vendor[];
  files: SampleFile[];
}

export interface Answers {
  cost?: string;
  carton?: Record<string, Basis>;
  missing?: "stop" | "keep";
}

/** Everything the reader decided about one file. It stays in the browser and goes along with each check. */
export interface Work {
  vendor: string;
  file_id?: string;
  file_name: string;
  grid?: string[][];
  email: string;
  reading?: EmailReading;
  answers: Answers;
  typed: Record<string, string>;
  move_limit: number;
  margin_limit: number;
}
