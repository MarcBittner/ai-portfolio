import { RETURN_SLOTS, STAGES, type Draft, type Order } from '../src/domain/orders.ts'
import { quote } from '../src/domain/rules.ts'

const MAX_ORDERS = 60

export class Refused extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const seed = (): Order[] => [
  { id: 'T-101', restaurantId: 'copper', zoneId: 'hills', lines: [{ dishId: 'chicken', qty: 2 }, { dishId: 'carrots', qty: 1 }], stage: 2 },
  { id: 'T-102', restaurantId: 'lantern', zoneId: 'midtown', lines: [{ dishId: 'risotto', qty: 1 }], stage: 1 },
  { id: 'T-103', restaurantId: 'harbor', zoneId: 'lakeside', lines: [{ dishId: 'halibut', qty: 2 }, { dishId: 'chowder', qty: 2 }], stage: 4 },
]

export class Store {
  orders: Order[] = seed()
  private keys = new Map<string, string>()
  private next = 104

  place(key: string, draft: Draft): { order: Order; replayed: boolean } {
    const earlier = this.orders.find((o) => o.id === this.keys.get(key))
    if (earlier) return { order: earlier, replayed: true }
    let checked
    try {
      if (!Array.isArray(draft.lines) || draft.lines.length === 0) throw new Error('The basket is empty')
      checked = quote(draft.restaurantId, draft.zoneId, draft.lines)
    } catch (e) {
      throw new Refused(422, (e as Error).message)
    }
    if (checked.tooFar.length) {
      throw new Refused(422, `${checked.tooFar.join(', ')} would not arrive at serving quality in this area`)
    }
    const order: Order = {
      id: `T-${this.next++}`,
      restaurantId: draft.restaurantId,
      zoneId: draft.zoneId,
      lines: draft.lines.map((l) => ({ dishId: l.dishId, qty: l.qty })),
      stage: 0,
    }
    this.orders.unshift(order)
    this.orders.length = Math.min(this.orders.length, MAX_ORDERS)
    this.keys.set(key, order.id)
    if (this.keys.size > MAX_ORDERS) this.keys.delete(this.keys.keys().next().value!)
    return { order, replayed: false }
  }

  private find(id: string): Order {
    const order = this.orders.find((o) => o.id === id)
    if (!order) throw new Refused(404, 'No such order')
    return order
  }

  advance(id: string): Order {
    const order = this.find(id)
    if (order.stage >= STAGES.length - 1) throw new Refused(409, 'This order is finished')
    if (order.stage === 4 && !order.returnSlot) throw new Refused(409, 'The customer has not picked a vessel pickup time')
    order.stage += 1
    return order
  }

  pickup(id: string, slot: string): Order {
    const order = this.find(id)
    if (!RETURN_SLOTS.includes(slot)) throw new Refused(422, 'Unknown pickup time')
    if (order.stage === STAGES.length - 1) throw new Refused(409, 'The vessels are already back')
    order.returnSlot = slot
    return order
  }

  reset() {
    this.orders = seed()
    this.keys.clear()
    this.next = 104
  }
}
