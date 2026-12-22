export interface Delivery { queue: string; status: string; receives: number; error: string; }
export interface Step { state: string; status: string; attempt: number; waitedSeconds: number; detail: string; }
export interface Line { at: number; component: string; message: string; }
export interface Order {
  id: string; item: string; quantity: number; scenario: string; fixed: boolean;
  deliveries: Delivery[]; steps: Step[]; outcome: string; log: Line[];
}
export interface Scenario { id: string; label: string; fix: string; }
export interface Console { orders: Order[]; scenarios: Scenario[]; queues: string[]; states: string[]; definition: unknown; }
export interface Answer { text: string; answeredBy: string; check: string; sources: { n: number; title: string; text: string }[]; }
