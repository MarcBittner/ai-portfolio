export const COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"] as const;
export type Compass = (typeof COMPASS)[number];

export type Unit = {
  id: string; name: string; acres: number; lat: number; lon: number; fuel: string;
  tempMin: number; tempMax: number; rhMin: number; rhMax: number; windMin: number; windMax: number;
  windFrom: Compass[];
};
export type Receptor = { id: string; name: string; kind: string; lat: number; lon: number };
export type Weather = { tempF: number; rh: number; windMph: number; windDir: Compass };
export type Check = { label: string; value: string; limit: string; pass: boolean };
export type Smoke = { receptor: string; kind: string; miles: number };
export type Verdict = "in" | "smoke" | "out";
export type Assessment = { verdict: Verdict; checks: Check[]; smoke: Smoke[] };

export const SMOKE_MILES = 5;
export const SMOKE_HALF_ANGLE = 30;

const rad = (d: number) => (d * Math.PI) / 180;

export function miles(aLat: number, aLon: number, bLat: number, bLon: number) {
  const h = Math.sin(rad(bLat - aLat) / 2) ** 2 + Math.cos(rad(aLat)) * Math.cos(rad(bLat)) * Math.sin(rad(bLon - aLon) / 2) ** 2;
  return 3958.8 * 2 * Math.asin(Math.sqrt(h));
}

export function bearing(aLat: number, aLon: number, bLat: number, bLon: number) {
  const y = Math.sin(rad(bLon - aLon)) * Math.cos(rad(bLat));
  const x = Math.cos(rad(aLat)) * Math.sin(rad(bLat)) - Math.sin(rad(aLat)) * Math.cos(rad(bLat)) * Math.cos(rad(bLon - aLon));
  return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
}

const angleBetween = (a: number, b: number) => Math.abs(((a - b + 540) % 360) - 180);

const range = (label: string, v: number, lo: number, hi: number, unit: string): Check => ({
  label, value: `${v}${unit}`, limit: `${lo} to ${hi}${unit}`, pass: v >= lo && v <= hi,
});

export function assess(unit: Unit, wx: Weather, receptors: Receptor[]): Assessment {
  const checks: Check[] = [
    range("Temperature", wx.tempF, unit.tempMin, unit.tempMax, " °F"),
    range("Relative humidity", wx.rh, unit.rhMin, unit.rhMax, "%"),
    range("Wind speed", wx.windMph, unit.windMin, unit.windMax, " mph"),
    { label: "Wind from", value: wx.windDir, limit: unit.windFrom.join(", "), pass: unit.windFrom.includes(wx.windDir) },
  ];
  const towards = (COMPASS.indexOf(wx.windDir) * 45 + 180) % 360;
  const smoke = receptors
    .map((r) => ({ r, d: miles(unit.lat, unit.lon, r.lat, r.lon) }))
    .filter(({ r, d }) => d <= SMOKE_MILES && angleBetween(bearing(unit.lat, unit.lon, r.lat, r.lon), towards) <= SMOKE_HALF_ANGLE)
    .map(({ r, d }) => ({ receptor: r.name, kind: r.kind, miles: Math.round(d * 10) / 10 }));
  const verdict: Verdict = checks.some((c) => !c.pass) ? "out" : smoke.length ? "smoke" : "in";
  return { verdict, checks, smoke };
}
