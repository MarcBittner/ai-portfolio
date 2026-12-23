import { restaurants, zones } from './menu.ts'
import { LOADING_MIN, quote, type Line } from './rules.ts'

export const STAGES = ['Placed', 'Cooking', 'Sealed', 'On the road', 'Delivered', 'Vessels returned'] as const
export const RETURN_SLOTS = ['Tonight 9 to 10 pm', 'Tomorrow 9 to 11 am', 'Tomorrow 5 to 7 pm']

export type Order = {
  id: string
  restaurantId: string
  zoneId: string
  lines: Line[]
  stage: number
  returnSlot?: string
}

export type Draft = Pick<Order, 'restaurantId' | 'zoneId' | 'lines'>

export function describe(order: Order) {
  const q = quote(order.restaurantId, order.zoneId, order.lines)
  const elapsed = order.stage <= 2 ? 0 : order.stage === 3 ? LOADING_MIN : q.sealedMin
  return {
    ...q,
    restaurant: restaurants.find((r) => r.id === order.restaurantId)!.name,
    zone: zones.find((z) => z.id === order.zoneId)!.name,
    stageName: STAGES[order.stage],
    holdLeft: q.holdMin - elapsed,
    spareAtDoor: q.holdMin - q.sealedMin,
  }
}
