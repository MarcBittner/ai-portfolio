import { CAMPGROUNDS, findCampground } from './catalog';

export const MAX_NIGHTS = 7;
export const MAX_ALERTS = 12;

export interface Alert {
  id: string;
  slug: string;
  checkIn: string;
  checkOut: string;
  status: 'waiting' | 'offered';
  site?: string;
}

export interface Notice {
  alertId: string;
  title: string;
  body: string;
}

export interface VisitorState {
  booked: Record<string, string[]>;
  alerts: Alert[];
  notices: Notice[];
  log: string[];
}

export type AlertRequest = Pick<Alert, 'id' | 'slug' | 'checkIn' | 'checkOut'>;

const DAY = 86_400_000;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

const toUtc = (date: string) => Date.parse(`${date}T00:00:00Z`);

export const isDate = (s: unknown): s is string =>
  typeof s === 'string' && DATE.test(s) && !Number.isNaN(toUtc(s)) && new Date(toUtc(s)).toISOString().startsWith(s);

/** Nights of a stay as calendar dates; the check-out day is not a night. Empty when the range is invalid. */
export function nights(checkIn: string, checkOut: string): string[] {
  if (!isDate(checkIn) || !isDate(checkOut)) return [];
  const count = (toUtc(checkOut) - toUtc(checkIn)) / DAY;
  if (count < 1 || count > MAX_NIGHTS) return [];
  return Array.from({ length: count }, (_, i) => new Date(toUtc(checkIn) + i * DAY).toISOString().slice(0, 10));
}

/** A night is a calendar date, so it is formatted in UTC and reads the same on every device. */
export const formatNight = (date: string) =>
  new Intl.DateTimeFormat('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' }).format(toUtc(date));

const key = (slug: string, site: string) => `${slug}/${site}`;

export function seedState(): VisitorState {
  const booked: Record<string, string[]> = {};
  for (const camp of CAMPGROUNDS) for (const site of camp.sites) booked[key(camp.slug, site)] = [...camp.soldOut];
  return { booked, alerts: [], notices: [], log: [] };
}

const isFree = (state: VisitorState, slug: string, site: string, date: string) => !state.booked[key(slug, site)]?.includes(date);

export function openSites(state: VisitorState, slug: string, stay: string[]): string[] {
  const camp = findCampground(slug);
  if (!camp || stay.length === 0) return [];
  return camp.sites.filter((site) => stay.every((d) => isFree(state, slug, site, d)));
}

/** Idempotent by id, so a queued request that is sent twice makes one alert. */
export function placeAlert(state: VisitorState, req: AlertRequest): 'added' | 'duplicate' | 'invalid' | 'open' | 'full' {
  const stay = nights(req.checkIn, req.checkOut);
  if (!findCampground(req.slug) || stay.length === 0 || !/^[\w-]{6,64}$/.test(req.id)) return 'invalid';
  const same = state.alerts.find(
    (a) => a.id === req.id || (a.slug === req.slug && a.checkIn === req.checkIn && a.checkOut === req.checkOut),
  );
  if (same) return 'duplicate';
  if (openSites(state, req.slug, stay).length > 0) return 'open';
  if (state.alerts.length >= MAX_ALERTS) return 'full';
  state.alerts.push({ id: req.id, slug: req.slug, checkIn: req.checkIn, checkOut: req.checkOut, status: 'waiting' });
  return 'added';
}

/** Offers in the order alerts were set. An offered site is held, so the next camper cannot get it too. */
export function match(state: VisitorState): void {
  for (const alert of state.alerts) {
    if (alert.status !== 'waiting') continue;
    const stay = nights(alert.checkIn, alert.checkOut);
    const site = openSites(state, alert.slug, stay)[0];
    if (!site) continue;
    alert.status = 'offered';
    alert.site = site;
    state.booked[key(alert.slug, site)].push(...stay);
    const name = findCampground(alert.slug)!.name;
    state.notices.unshift({
      alertId: alert.id,
      title: `${name} opened for your dates`,
      body: `Site ${site} is held for you: ${formatNight(alert.checkIn)} to ${formatNight(alert.checkOut)}.`,
    });
    state.log.unshift(`Message sent: ${name} site ${site}, all ${stay.length} night(s) open.`);
  }
}

/** Another camper cancels one night, on the site closest to covering the first waiting stay. */
export function cancelOneNight(state: VisitorState): boolean {
  const alert = state.alerts.find((a) => a.status === 'waiting');
  if (!alert) return false;
  const camp = findCampground(alert.slug)!;
  const stay = nights(alert.checkIn, alert.checkOut);
  const freeCount = (site: string) => stay.filter((d) => isFree(state, camp.slug, site, d)).length;
  const offered = new Set(state.alerts.filter((a) => a.slug === camp.slug && a.site).map((a) => a.site));
  const sites = camp.sites.filter((s) => !offered.has(s));
  const site = (sites.length ? sites : camp.sites).reduce((best, s) => (freeCount(s) > freeCount(best) ? s : best));
  const night = stay.find((d) => !isFree(state, camp.slug, site, d));
  if (!night) return false;
  state.booked[key(camp.slug, site)] = state.booked[key(camp.slug, site)].filter((d) => d !== night);
  const open = freeCount(site);
  state.log.unshift(
    `Cancellation: ${camp.name} site ${site}, ${formatNight(night)}. ${open} of ${stay.length} night(s) open` +
      (open < stay.length ? ', no message yet.' : '.'),
  );
  match(state);
  return true;
}
