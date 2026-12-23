import { dishes, zones, type Dish } from './menu.ts'

export const LOADING_MIN = 8
export const DOOR_MIN = 5
export const TIGHT_MIN = 10
export const VESSEL_DEPOSIT = 6

export type Line = { dishId: string; qty: number }
export type Fit = 'holds' | 'tight' | 'too far'

export function dishById(id: string): Dish | undefined {
  return dishes.find((d) => d.id === id)
}

export function sealedMinutes(restaurantId: string, zoneId: string): number {
  const drive = zones.find((z) => z.id === zoneId)?.driveMin[restaurantId]
  if (drive === undefined) throw new Error('Unknown restaurant or delivery area')
  return LOADING_MIN + drive + DOOR_MIN
}

export function fit(dish: Dish, zoneId: string): { margin: number; fit: Fit } {
  const margin = dish.holdMin - sealedMinutes(dish.restaurantId, zoneId)
  return { margin, fit: margin < 0 ? 'too far' : margin < TIGHT_MIN ? 'tight' : 'holds' }
}

export function quote(restaurantId: string, zoneId: string, lines: Line[]) {
  const picked = lines.map((l) => {
    const dish = dishById(l.dishId)
    if (!dish || dish.restaurantId !== restaurantId) throw new Error('That dish is not on this menu')
    if (!Number.isInteger(l.qty) || l.qty < 1 || l.qty > 9) throw new Error('Quantity must be 1 to 9')
    return { dish, qty: l.qty }
  })
  if (new Set(picked.map((p) => p.dish.id)).size !== picked.length) throw new Error('Each dish can appear once')
  const vessels = picked.reduce((n, p) => n + p.qty, 0)
  const food = picked.reduce((n, p) => n + p.dish.price * p.qty, 0)
  const tooFar = picked.filter((p) => fit(p.dish, zoneId).fit === 'too far').map((p) => p.dish.name)
  const holdMin = picked.length ? Math.min(...picked.map((p) => p.dish.holdMin)) : 0
  return {
    vessels,
    food,
    deposit: vessels * VESSEL_DEPOSIT,
    total: food + vessels * VESSEL_DEPOSIT,
    holdMin,
    sealedMin: sealedMinutes(restaurantId, zoneId),
    tooFar,
  }
}
