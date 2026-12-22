export const DAYPARTS = ['morning', 'midday', 'evening'] as const;
export type Daypart = (typeof DAYPARTS)[number];
export const DAYPART_HOURS: Record<Daypart, [number, number]> = { morning: [8, 12], midday: [12, 16], evening: [16, 20] };
export const DAYPART_SECONDS = 4 * 3600;

export const ZONES = ['entrance', 'aisle', 'checkout'] as const;
export type Zone = (typeof ZONES)[number];

export interface LoopTemplate { vendorId: string; vendorName: string; loopSeconds: number; adSeconds: number }
export const VENDORS: LoopTemplate[] = [
  { vendorId: 'northlight', vendorName: 'Northlight Signage', loopSeconds: 180, adSeconds: 60 },
  { vendorId: 'brightaisle', vendorName: 'BrightAisle Screens', loopSeconds: 120, adSeconds: 30 },
];

export interface Store { id: string; name: string; region: 'north' | 'south'; vendorId: string }
export const STORES: Store[] = [
  { id: 'N01', name: 'Harbor Road', region: 'north', vendorId: 'northlight' },
  { id: 'N02', name: 'Mill Square', region: 'north', vendorId: 'northlight' },
  { id: 'N03', name: 'Kiln Street', region: 'north', vendorId: 'brightaisle' },
  { id: 'S01', name: 'Orchard Park', region: 'south', vendorId: 'northlight' },
  { id: 'S02', name: 'Ferry Cross', region: 'south', vendorId: 'brightaisle' },
  { id: 'S03', name: 'Lime Grove', region: 'south', vendorId: 'brightaisle' },
];

export interface Screen { id: string; storeId: string; zone: Zone; vendorId: string }
export const SCREENS: Screen[] = STORES.flatMap((s) =>
  ZONES.map((zone) => ({ id: `${s.id}-${zone}`, storeId: s.id, zone, vendorId: s.vendorId })),
);

export const template = (vendorId: string): LoopTemplate => {
  const t = VENDORS.find((v) => v.vendorId === vendorId);
  if (!t) throw new Error(`unknown vendor ${vendorId}`);
  return t;
};
export const loopsPerDaypart = (vendorId: string): number => Math.floor(DAYPART_SECONDS / template(vendorId).loopSeconds);
export const adCapacitySeconds = (vendorId: string): number => loopsPerDaypart(vendorId) * template(vendorId).adSeconds;
