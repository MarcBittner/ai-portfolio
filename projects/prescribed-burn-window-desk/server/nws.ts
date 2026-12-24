import { COMPASS, type Compass, type Unit, type Weather } from "./rules";

export class UpstreamError extends Error {}

type Period = { startTime: string; temperature: number; windSpeed: string; windDirection: string; relativeHumidity?: { value: number | null } };

const toCompass = (d: string): Compass => {
  const degrees: Record<string, number> = { N: 0, NNE: 22.5, NE: 45, ENE: 67.5, E: 90, ESE: 112.5, SE: 135, SSE: 157.5, S: 180, SSW: 202.5, SW: 225, WSW: 247.5, W: 270, WNW: 292.5, NW: 315, NNW: 337.5 };
  const deg = degrees[d];
  if (deg === undefined) throw new UpstreamError(`Unknown wind direction "${d}"`);
  return COMPASS[Math.round(deg / 45) % 8]!;
};

export function pickAfternoon(periods: Period[], date: string): Weather & { hour: number } {
  // The hourly feed drops past hours, so after 1 pm the day starts at the current one.
  const p = periods.find((x) => x.startTime.startsWith(date) && Number(x.startTime.slice(11, 13)) >= 13);
  if (!p || p.relativeHumidity?.value == null) throw new UpstreamError(`The forecast has no afternoon hour for ${date}`);
  return {
    hour: Number(p.startTime.slice(11, 13)),
    tempF: p.temperature, rh: p.relativeHumidity.value,
    windMph: Math.max(...(p.windSpeed.match(/\d+/g) ?? ["0"]).map(Number)),
    windDir: toCompass(p.windDirection),
  };
}

const cache = new Map<string, { at: number; periods: Period[] }>();

async function getJson(url: string, fetcher: typeof fetch) {
  const res = await fetcher(url, { headers: { "User-Agent": "prescribed-burn-window-desk demo", Accept: "application/geo+json" }, signal: AbortSignal.timeout(8000) });
  if (!res.ok) throw new UpstreamError(`The weather service answered ${res.status}`);
  return (await res.json()) as { properties: Record<string, unknown> };
}

export async function liveWeather(unit: Unit, date: string, fetcher: typeof fetch = fetch) {
  try {
    let hit = cache.get(unit.id);
    if (!hit || Date.now() - hit.at > 600_000) {
      const point = await getJson(`https://api.weather.gov/points/${unit.lat},${unit.lon}`, fetcher);
      const hourly = await getJson(String(point.properties.forecastHourly), fetcher);
      hit = { at: Date.now(), periods: hourly.properties.periods as Period[] };
      cache.set(unit.id, hit);
    }
    return pickAfternoon(hit.periods, date);
  } catch (e) {
    if (e instanceof UpstreamError) throw e;
    throw new UpstreamError("The weather service did not answer in time");
  }
}
