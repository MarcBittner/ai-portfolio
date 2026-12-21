export type Region = "north" | "south" | "east" | "west";
export type Segment = "new" | "loyal" | "vip";
export type Channel = "email" | "sms" | "push";

export interface Customer { id: number; region: Region; segment: Segment; optedIn: boolean; daysSinceOrder: number }
export interface Order { customerId: number; amount: number }
export interface Send { customerId: number; channel: Channel; converted: boolean }
export interface Warehouse { customers: Customer[]; orders: Order[]; sends: Send[] }

function prng(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const REGIONS: Region[] = ["north", "south", "east", "west"];
const SEGMENTS: Segment[] = ["new", "loyal", "vip"];
const CHANNELS: Channel[] = ["email", "sms", "push"];
const LIFT: Record<Channel, number> = { email: 0.12, sms: 0.2, push: 0.07 };

export function buildWarehouse(seed = 7, size = 900): Warehouse {
  const r = prng(seed);
  const customers: Customer[] = [];
  const orders: Order[] = [];
  const sends: Send[] = [];
  for (let id = 1; id <= size; id++) {
    const segment = SEGMENTS[Math.floor(r() * r() * 3)]!;
    const c: Customer = {
      id,
      region: REGIONS[Math.floor(r() * 4)]!,
      segment,
      optedIn: r() < 0.62,
      daysSinceOrder: Math.floor(r() * 240),
    };
    customers.push(c);
    const n = 1 + Math.floor(r() * (segment === "vip" ? 7 : segment === "loyal" ? 4 : 2));
    for (let i = 0; i < n; i++) orders.push({ customerId: id, amount: Math.round((18 + r() * 90 * (segment === "vip" ? 3 : 1)) * 100) / 100 });
    const k = Math.floor(r() * 3);
    for (let i = 0; i < k; i++) {
      const channel = CHANNELS[Math.floor(r() * 3)]!;
      sends.push({ customerId: id, channel, converted: r() < LIFT[channel] });
    }
  }
  return { customers, orders, sends };
}
