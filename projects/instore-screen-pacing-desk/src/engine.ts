import {
  DAYPARTS, SCREENS, STORES, ZONES, adCapacitySeconds, loopsPerDaypart, template,
  type Daypart, type Screen, type Zone,
} from './network.js';

export type Goal = { type: 'share_of_loop'; percent: number } | { type: 'plays'; perDaypart: number };

export interface CampaignRequest {
  advertiser: string;
  category: string;
  spotSeconds: number;
  region: 'all' | 'north' | 'south';
  zone: Zone;
  dayparts: Daypart[];
  goal: Goal;
  exclusive: boolean;
}
export interface Campaign extends CampaignRequest { id: string }

/** plays is what the booking asks of this screen in this daypart, including any make-good added later. */
export interface Line {
  campaignId: string; screenId: string; daypart: Daypart; spotSeconds: number;
  booked: number; makeGood: number; confirmed: number; released: number;
}

export interface AvailCell {
  screenId: string; storeId: string; daypart: Daypart;
  capacitySeconds: number; freeSeconds: number; wantedPlays: number; fitPlays: number;
  limit: 'sold out' | 'exclusivity' | null;
}

export interface ProofEvent {
  eventId: string; vendorId: string; screenId: string; campaignId: string; daypart: Daypart; plays: number;
}

export interface Note { daypart: Daypart; text: string }

export class Engine {
  campaigns: Campaign[] = [];
  lines: Line[] = [];
  notes: Note[] = [];
  offline = new Set<string>();
  played = 0;
  private seen = new Set<string>();
  private owedByCampaign = new Map<string, number>();

  get nextDaypart(): Daypart | null {
    return DAYPARTS[this.played] ?? null;
  }

  usedSeconds(screenId: string, daypart: Daypart): number {
    return this.lines
      .filter((l) => l.screenId === screenId && l.daypart === daypart)
      .reduce((n, l) => n + (l.booked + l.makeGood - l.released) * l.spotSeconds, 0);
  }

  private blockedByExclusivity(c: CampaignRequest & { id?: string }, screenId: string, daypart: Daypart): boolean {
    return this.lines.some((l) => {
      if (l.screenId !== screenId || l.daypart !== daypart || l.campaignId === c.id) return false;
      const other = this.campaign(l.campaignId);
      return other.category === c.category && (other.exclusive || c.exclusive);
    });
  }

  campaign(id: string): Campaign {
    const c = this.campaigns.find((x) => x.id === id);
    if (!c) throw new Error(`unknown campaign ${id}`);
    return c;
  }

  private targets(req: CampaignRequest): Screen[] {
    const stores = new Set(STORES.filter((s) => req.region === 'all' || s.region === req.region).map((s) => s.id));
    return SCREENS.filter((s) => s.zone === req.zone && stores.has(s.storeId));
  }

  private wanted(req: CampaignRequest, vendorId: string): number {
    if (req.goal.type === 'plays') return req.goal.perDaypart;
    return Math.floor((adCapacitySeconds(vendorId) * req.goal.percent) / 100 / req.spotSeconds);
  }

  avails(req: CampaignRequest) {
    const cells: AvailCell[] = [];
    for (const screen of this.targets(req)) {
      for (const daypart of DAYPARTS.filter((d, i) => i >= this.played && req.dayparts.includes(d))) {
        const capacitySeconds = adCapacitySeconds(screen.vendorId);
        const freeSeconds = Math.max(0, capacitySeconds - this.usedSeconds(screen.id, daypart));
        const wantedPlays = this.wanted(req, screen.vendorId);
        const excluded = this.blockedByExclusivity(req, screen.id, daypart);
        const fitPlays = excluded ? 0 : Math.min(wantedPlays, Math.floor(freeSeconds / req.spotSeconds));
        cells.push({
          screenId: screen.id, storeId: screen.storeId, daypart, capacitySeconds, freeSeconds, wantedPlays, fitPlays,
          limit: excluded ? 'exclusivity' : fitPlays < wantedPlays ? 'sold out' : null,
        });
      }
    }
    const sum = (k: 'wantedPlays' | 'fitPlays') => cells.reduce((n, c) => n + c[k], 0);
    return { cells, wantedPlays: sum('wantedPlays'), fitPlays: sum('fitPlays') };
  }

  book(req: CampaignRequest): Campaign {
    const { cells, fitPlays } = this.avails(req);
    if (fitPlays === 0) throw new Error('nothing to book: no free inventory for this request');
    const campaign: Campaign = { ...req, id: `C${this.campaigns.length + 1}` };
    this.campaigns.push(campaign);
    for (const c of cells) {
      if (c.fitPlays === 0) continue;
      this.lines.push({
        campaignId: campaign.id, screenId: c.screenId, daypart: c.daypart, spotSeconds: req.spotSeconds,
        booked: c.fitPlays, makeGood: 0, confirmed: 0, released: 0,
      });
    }
    return campaign;
  }

  /** What a vendor receives: how many plays per screen and daypart. The vendor sequences its own loop. */
  deliveryIntent(vendorId: string, daypart: Daypart) {
    const t = template(vendorId);
    return {
      vendorId, daypart, loopSeconds: t.loopSeconds, adSeconds: t.adSeconds, loops: loopsPerDaypart(vendorId),
      screens: SCREENS.filter((s) => s.vendorId === vendorId).map((s) => ({
        screenId: s.id,
        lines: this.lines
          .filter((l) => l.screenId === s.id && l.daypart === daypart && l.booked + l.makeGood > 0)
          .map((l) => ({ campaignId: l.campaignId, spotSeconds: l.spotSeconds, plays: l.booked + l.makeGood })),
      })),
    };
  }

  recordProof(e: ProofEvent): 'accepted' | 'duplicate' {
    const key = `${e.vendorId}/${e.eventId}`;
    if (this.seen.has(key)) return 'duplicate';
    const screen = SCREENS.find((s) => s.id === e.screenId);
    if (!screen || screen.vendorId !== e.vendorId) throw new Error(`screen ${e.screenId} does not belong to ${e.vendorId}`);
    if (DAYPARTS.indexOf(e.daypart) > this.played) throw new Error(`daypart ${e.daypart} has not started`);
    const line = this.lines.find(
      (l) => l.campaignId === e.campaignId && l.screenId === e.screenId && l.daypart === e.daypart,
    );
    if (!line) throw new Error('no delivery intent matches this proof of play');
    const open = line.booked + line.makeGood - line.confirmed - line.released;
    if (e.plays > open) throw new Error(`proof of ${e.plays} plays exceeds the ${open} still open on this line`);
    this.seen.add(key);
    line.confirmed += e.plays;
    return 'accepted';
  }

  /** Releases whatever has no proof for the daypart, then places it again on inventory that can still play it. */
  closeDaypart(daypart: Daypart): void {
    if (DAYPARTS[this.played] !== daypart) throw new Error(`the open daypart is ${this.nextDaypart ?? 'none'}`);
    const missed: { line: Line; plays: number }[] = [];
    for (const line of this.lines.filter((l) => l.daypart === daypart)) {
      const open = line.booked + line.makeGood - line.confirmed - line.released;
      if (open > 0) {
        line.released += open;
        missed.push({ line, plays: open });
      }
    }
    this.played += 1;
    for (const m of missed) this.makeGood(m.line, m.plays);
  }

  private makeGood(from: Line, plays: number): void {
    const c = this.campaign(from.campaignId);
    const origin = SCREENS.find((s) => s.id === from.screenId)!;
    const region = STORES.find((s) => s.id === origin.storeId)!.region;
    const later = DAYPARTS.slice(this.played).filter((d) => c.dayparts.includes(d));
    // Same store first (another zone), then the same zone elsewhere in the region.
    const candidates = [
      ...SCREENS.filter((s) => s.storeId === origin.storeId),
      ...SCREENS.filter(
        (s) => s.storeId !== origin.storeId && s.zone === origin.zone && STORES.find((x) => x.id === s.storeId)!.region === region,
      ),
    ].filter((s) => !this.offline.has(s.id));
    let left = plays;
    const placed: string[] = [];
    for (const screen of candidates) {
      for (const daypart of later) {
        if (left === 0) break;
        if (this.blockedByExclusivity(c, screen.id, daypart)) continue;
        const free = adCapacitySeconds(screen.vendorId) - this.usedSeconds(screen.id, daypart);
        const fit = Math.min(left, Math.max(0, Math.floor(free / from.spotSeconds)));
        if (fit === 0) continue;
        let line = this.lines.find((l) => l.campaignId === c.id && l.screenId === screen.id && l.daypart === daypart);
        if (!line) {
          line = {
            campaignId: c.id, screenId: screen.id, daypart, spotSeconds: from.spotSeconds,
            booked: 0, makeGood: 0, confirmed: 0, released: 0,
          };
          this.lines.push(line);
        }
        line.makeGood += fit;
        left -= fit;
        placed.push(`${fit} on ${screen.id} ${daypart}`);
      }
    }
    if (left > 0) this.owedByCampaign.set(c.id, (this.owedByCampaign.get(c.id) ?? 0) + left);
    this.notes.push({
      daypart: from.daypart,
      text:
        `${c.advertiser}: no proof for ${plays} plays on ${from.screenId}. ` +
        (placed.length ? `Make-good ${placed.join(', ')}.` : 'No inventory left for a make-good.') +
        (left > 0 ? ` ${left} still owed.` : ''),
    });
  }

  pacing() {
    return this.campaigns.map((c) => {
      const lines = this.lines.filter((l) => l.campaignId === c.id);
      const sum = (f: (l: Line) => number) => lines.reduce((n, l) => n + f(l), 0);
      return {
        campaignId: c.id,
        advertiser: c.advertiser,
        booked: sum((l) => l.booked),
        confirmed: sum((l) => l.confirmed),
        released: sum((l) => l.released),
        makeGood: sum((l) => l.makeGood),
        scheduled: sum((l) => l.booked + l.makeGood - l.confirmed - l.released),
        owed: this.owedByCampaign.get(c.id) ?? 0,
      };
    });
  }

  /** The simulated vendors report every online screen as fully played. */
  playNext(): void {
    const daypart = this.nextDaypart;
    if (!daypart) throw new Error('the trading day is over');
    for (const line of [...this.lines]) {
      if (line.daypart !== daypart || this.offline.has(line.screenId)) continue;
      const open = line.booked + line.makeGood - line.confirmed - line.released;
      if (open <= 0) continue;
      const vendorId = SCREENS.find((s) => s.id === line.screenId)!.vendorId;
      this.recordProof({
        eventId: `sim-${line.campaignId}-${line.screenId}-${daypart}`, vendorId,
        screenId: line.screenId, campaignId: line.campaignId, daypart, plays: open,
      });
    }
    this.closeDaypart(daypart);
  }

  setOffline(screenId: string, isOffline: boolean): void {
    if (!SCREENS.some((s) => s.id === screenId)) throw new Error(`unknown screen ${screenId}`);
    if (isOffline) this.offline.add(screenId);
    else this.offline.delete(screenId);
  }

  loop(screenId: string, daypart: Daypart) {
    const screen = SCREENS.find((s) => s.id === screenId);
    if (!screen) throw new Error(`unknown screen ${screenId}`);
    const t = template(screen.vendorId);
    const loops = loopsPerDaypart(screen.vendorId);
    const slots = this.lines
      .filter((l) => l.screenId === screenId && l.daypart === daypart && l.booked + l.makeGood > 0)
      .map((l) => ({
        campaignId: l.campaignId,
        advertiser: this.campaign(l.campaignId).advertiser,
        secondsPerLoop: ((l.booked + l.makeGood) * l.spotSeconds) / loops,
      }));
    return { screenId, daypart, vendorName: t.vendorName, loopSeconds: t.loopSeconds, adSeconds: t.adSeconds, slots };
  }

  static seeded(): Engine {
    const e = new Engine();
    const all = [...DAYPARTS];
    e.book({ advertiser: 'Sunfield Juice', category: 'drinks', spotSeconds: 10, region: 'all', zone: 'entrance', dayparts: all, goal: { type: 'share_of_loop', percent: 40 }, exclusive: false });
    e.book({ advertiser: 'Copperpot Coffee', category: 'coffee', spotSeconds: 15, region: 'north', zone: 'aisle', dayparts: all, goal: { type: 'plays', perDaypart: 120 }, exclusive: true });
    e.book({ advertiser: 'Meadowmilk', category: 'dairy', spotSeconds: 10, region: 'all', zone: 'aisle', dayparts: ['midday', 'evening'], goal: { type: 'share_of_loop', percent: 50 }, exclusive: false });
    return e;
  }
}

export { DAYPARTS, ZONES };
