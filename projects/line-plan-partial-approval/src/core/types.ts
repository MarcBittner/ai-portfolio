export interface Fabric {
  name: string;
  perYard: number;
  /** Index into MONTHS: the first delivery month the mill can serve. */
  arrives: number;
  /** Item groups this cloth suits. */
  groups: string[];
}

export interface Item {
  n: number;
  name: string;
  group: string;
  price: number;
  fabric: string;
  month: number;
  pieces: number;
  yards: number;
  make: number;
  ordered: boolean;
  remark?: string;
  version: number;
}

export type Plan = Item[];

export type Field = 'price' | 'fabric' | 'month';

export interface Change {
  id: number;
  item: number;
  field: Field;
  from: number | string;
  to: number | string;
  reason: string;
}

export interface FabricUse {
  fabric: string;
  yards: number;
}

export interface Figures {
  /** All planned sales minus all costs, divided by all planned sales. */
  markup: number;
  under50: number;
  groupsWithoutUnder50: string[];
  short: FabricUse[];
}
