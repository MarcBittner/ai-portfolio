import { evaluate, problemCount, type CustomerRules, type Policy, type Requirement } from './rules.ts';

export interface Customer extends CustomerRules {
  _id: string;
  name: string;
}

export interface Vendor {
  _id: string;
  customerId: string;
  name: string;
  trade: string;
  broker: string;
}

export interface Event {
  at: Date;
  text: string;
}

export interface Submission {
  _id: string;
  customerId: string;
  vendorId: string;
  receivedOn: string;
  startsOn: string;
  holderName: string;
  policies: Policy[];
  problems: number;
  status: 'pending' | 'approved' | 'exception' | 'returned';
  version: number;
  correction: string | null;
  history: Event[];
}

export const CUSTOMERS: Customer[] = [
  {
    _id: 'harbor',
    name: 'Harbor Point Properties',
    holderName: 'Harbor Point Properties LLC',
    requirements: [
      { coverage: 'general', minLimit: 1_000_000 },
      { coverage: 'auto', minLimit: 1_000_000 },
      { coverage: 'workers', minLimit: 0 },
    ],
    needsAdditionalInsured: true,
    needsWaiver: false,
  },
  {
    _id: 'ridgeline',
    name: 'Ridgeline Builders',
    holderName: 'Ridgeline Builders Inc.',
    requirements: [
      { coverage: 'general', minLimit: 2_000_000 },
      { coverage: 'auto', minLimit: 1_000_000 },
      { coverage: 'workers', minLimit: 0 },
      { coverage: 'umbrella', minLimit: 5_000_000 },
    ],
    needsAdditionalInsured: true,
    needsWaiver: true,
  },
];

const FIRST = ['Alder', 'Beacon', 'Cobalt', 'Delta', 'Ember', 'Falcon', 'Granite', 'Hollow', 'Iron', 'Juniper', 'Keystone', 'Lumen', 'Meridian', 'Northgate', 'Orchard', 'Pioneer', 'Quarry', 'Redwood', 'Summit', 'Tidewater'];
const TRADES = ['Electrical', 'Roofing', 'Plumbing', 'Glazing', 'Paving', 'Landscaping', 'Elevator service', 'Fire protection', 'Painting', 'Demolition', 'Masonry', 'HVAC'];
const SUFFIX = ['Co.', 'Services', 'Group', 'Works'];
const BROKERS = ['Lakeshore Insurance Agency', 'Union Street Brokers', 'Cedar Risk Partners', 'Bayview Coverage'];

export const day = (base: Date, offset: number) => new Date(base.getTime() + offset * 86_400_000).toISOString().slice(0, 10);

export function generate(today: Date, pendingPerCustomer = 24, decidedPerCustomer = 3000) {
  let seed = 7;
  const rand = (n: number) => {
    seed = (seed * 48271) % 2147483647;
    return seed % n;
  };
  const vendors: Vendor[] = [];
  const submissions: Submission[] = [];

  for (const customer of CUSTOMERS) {
    const ids: string[] = [];
    for (let i = 0; i < 240; i++) {
      const trade = TRADES[i % TRADES.length]!;
      const id = `${customer._id}-v${i}`;
      ids.push(id);
      vendors.push({
        _id: id,
        customerId: customer._id,
        name: `${FIRST[i % FIRST.length]} ${trade} ${SUFFIX[Math.floor(i / 60)]}`,
        trade,
        broker: BROKERS[rand(BROKERS.length)]!,
      });
    }

    const make = (n: number, pending: boolean): Submission => {
      const startsOn = day(today, pending ? 1 + ((n * 7) % 45) : -(1 + rand(700)));
      const policies: Policy[] = customer.requirements.map((r: Requirement) => ({
        coverage: r.coverage,
        limit: r.minLimit,
        expiresOn: day(new Date(startsOn), 30 + rand(300)),
        additionalInsured: r.coverage === 'general',
        waiverOfSubrogation: r.coverage === 'general',
      }));
      let holderName = customer.holderName;
      const flaw = pending ? n % 8 : 0;
      const general = policies[0]!;
      if (flaw === 1) general.limit = general.limit / 2;
      if (flaw === 2) policies[2]!.expiresOn = day(new Date(startsOn), -10);
      if (flaw === 3) general.additionalInsured = false;
      if (flaw === 4) policies.splice(1, 1);
      if (flaw === 5) {
        holderName = holderName.replace(/ (LLC|Inc\.)$/, '');
        general.limit = general.limit / 2;
      }
      const at = new Date(`${day(today, pending ? -(n % 6) : -(750 - rand(40)))}T16:00:00Z`);
      return {
        _id: `${customer._id}-${pending ? 'p' : 'd'}${n}`,
        customerId: customer._id,
        vendorId: ids[pending ? (n * 11) % ids.length : rand(ids.length)]!,
        receivedOn: at.toISOString().slice(0, 10),
        startsOn,
        holderName,
        policies,
        problems: problemCount(evaluate({ holderName, policies }, customer, startsOn)),
        status: pending ? 'pending' : 'approved',
        version: pending ? 0 : 1,
        correction: null,
        history: [{ at, text: 'Certificate received from the broker and checked automatically.' }],
      };
    };

    for (let n = 0; n < decidedPerCustomer; n++) submissions.push(make(n, false));
    for (let n = 0; n < pendingPerCustomer; n++) submissions.push(make(n, true));
  }
  return { vendors, submissions };
}
