export type Vessel = 'Wide bowl' | 'Flat tray' | 'Ramekin'
export type Dish = { id: string; restaurantId: string; name: string; price: number; holdMin: number; vessel: Vessel }
export type Restaurant = { id: string; name: string; style: string }
export type Zone = { id: string; name: string; driveMin: Record<string, number> }

export const restaurants: Restaurant[] = [
  { id: 'harbor', name: 'Harbor Room', style: 'Seafood' },
  { id: 'copper', name: 'Copper Hearth', style: 'Wood fire' },
  { id: 'lantern', name: 'Lantern Table', style: 'Northern Italian' },
]

export const dishes: Dish[] = [
  { id: 'scallops', restaurantId: 'harbor', name: 'Seared scallops', price: 34, holdMin: 45, vessel: 'Flat tray' },
  { id: 'chowder', restaurantId: 'harbor', name: 'Lobster bisque', price: 18, holdMin: 90, vessel: 'Wide bowl' },
  { id: 'halibut', restaurantId: 'harbor', name: 'Roast halibut', price: 39, holdMin: 60, vessel: 'Flat tray' },
  { id: 'shortrib', restaurantId: 'copper', name: 'Braised short rib', price: 36, holdMin: 95, vessel: 'Wide bowl' },
  { id: 'chicken', restaurantId: 'copper', name: 'Hearth chicken', price: 28, holdMin: 70, vessel: 'Flat tray' },
  { id: 'carrots', restaurantId: 'copper', name: 'Charred carrots', price: 12, holdMin: 65, vessel: 'Ramekin' },
  { id: 'risotto', restaurantId: 'lantern', name: 'Mushroom risotto', price: 27, holdMin: 40, vessel: 'Wide bowl' },
  { id: 'ragu', restaurantId: 'lantern', name: 'Tagliatelle ragu', price: 26, holdMin: 55, vessel: 'Wide bowl' },
  { id: 'brulee', restaurantId: 'lantern', name: 'Creme brulee', price: 11, holdMin: 80, vessel: 'Ramekin' },
]

export const zones: Zone[] = [
  { id: 'midtown', name: 'Midtown', driveMin: { harbor: 14, copper: 18, lantern: 12 } },
  { id: 'lakeside', name: 'Lakeside', driveMin: { harbor: 33, copper: 26, lantern: 30 } },
  { id: 'hills', name: 'North Hills', driveMin: { harbor: 52, copper: 47, lantern: 44 } },
]
