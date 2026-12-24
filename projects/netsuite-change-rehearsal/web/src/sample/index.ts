import type { Change, Input, SourceFile } from '../engine/types'
import orders from './orders.csv?raw'

const production = import.meta.glob<string>('./production/*', { query: '?raw', import: 'default', eager: true })
const changes = import.meta.glob<string>('./changes/*/*', { query: '?raw', import: 'default', eager: true })

const filesUnder = (all: Record<string, string>, prefix: string): SourceFile[] =>
  Object.keys(all)
    .filter((path) => path.startsWith(prefix))
    .sort()
    .map((path) => ({ name: path.slice(prefix.length), text: all[path] }))

const change = (id: string, rest: Omit<Change, 'id' | 'files' | 'received'>): Change => {
  const files = filesUnder(changes, `./changes/${id}/`)
  return { id, ...rest, files, received: files }
}

export const sample = (): Input => ({
  orders,
  production: filesUnder(production, './production/'),
  capacity: 4,
  changes: [
    change('CR-118', {
      title: 'Hold orders from past-due customers',
      asks: 'Finance wants to approve an order by hand when the customer is past due and the order is over $5,000.',
      worth: 9000,
      who: '{customer.daysoverdue} > 0 AND {total} > 5000',
      then: "{orderstatus} = 'A'",
      mayWait: true,
    }),
    change('CR-121', {
      title: 'Require a sales channel on orders',
      asks: 'Finance reports margin by channel and wants the field filled on each order.',
      worth: 3000,
      who: '',
      then: '{custbody_sales_channel} IS NOT NULL',
      mayWait: false,
    }),
    change('CR-124', {
      title: 'Ship western orders from Reno',
      asks: 'Operations wants orders for AZ, CA, NV, OR and WA to ship from the Reno warehouse, location 14.',
      worth: 6500,
      who: "{shipstate} IN ('AZ', 'CA', 'NV', 'OR', 'WA')",
      then: '{location} = 14',
      mayWait: false,
    }),
    change('CR-126', {
      title: 'Keep samples out of the warehouse feed',
      asks: 'Operations packs samples in the office, so they should not reach the 3PL.',
      worth: 1200,
      who: "{custbody_order_kind} = 'SAMPLE'",
      then: "{sent} = 'F'",
      mayWait: true,
    }),
    change('CR-129', {
      title: 'Let AP clerks look up vendor terms',
      asks: 'Accounts payable needs to see vendor records while paying bills.',
      worth: 800,
      who: '',
      then: '',
      mayWait: false,
    }),
  ],
})
