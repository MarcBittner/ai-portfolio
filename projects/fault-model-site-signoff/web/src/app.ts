import { Component, computed, HostListener, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Build, judge, Question, Result, Rules, Setting, Split } from './api';
import { OwnWafers } from './own-wafers';
import { SitePanel } from './site-panel';
import { Action, BUILDS, fromHash, guide, headline, money, SPLITS, toHash, VERDICTS } from './view';

const RULES: Rules = { max_disagree_pct: 0.5, min_fault_lots: 6, min_good_per_chamber: 50, max_false_per_100: 3 };
const LIMITS: Record<keyof Rules, [number, number]> = {
  max_disagree_pct: [0, 100], min_fault_lots: [1, 1000], min_good_per_chamber: [1, 100_000], max_false_per_100: [0, 100],
};

@Component({
  selector: 'app-root',
  imports: [FormsModule, OwnWafers, SitePanel],
  templateUrl: './app.html',
})
export class App {
  readonly splits = Object.entries(SPLITS) as [Split, string][];
  readonly builds = Object.entries(BUILDS) as [Build, string][];
  readonly verdicts = VERDICTS;
  readonly money = money;
  readonly place = signal(fromHash(location.hash));
  readonly settings = signal<Record<string, Setting>>({});
  readonly rules = signal<Rules>({ ...RULES });
  /** What the visitor typed, also when it is no rule yet. */
  readonly typedRules = signal<Record<keyof Rules, number | null>>({ ...RULES });
  readonly own = signal<{ csv: string; name: string; level: number } | null>(null);
  readonly result = signal<Result | null>(null);
  readonly error = signal('');
  readonly ruleProblem = signal('');
  readonly busy = signal(false);
  readonly ownOpen = signal(false);
  readonly headline = computed(() => headline(this.result()?.sites ?? []));
  readonly site = computed(() => this.result()?.sites.find(s => s.site === this.place().site) ?? null);
  readonly next = computed(() => { const r = this.result(); return r && guide(r, this.site()?.site ?? null); });
  readonly question = computed<Question>(() => {
    const own = this.own();
    return { split: this.place().split, build: this.place().build, settings: this.settings(), rules: this.rules(),
      ...(own ? { csv: own.csv, release_level: own.level } : {}) };
  });
  private asked = 0;
  private timer = 0;

  constructor() {
    void this.ask();
  }

  @HostListener('window:hashchange')
  moved(): void {
    const before = this.place(), now = fromHash(location.hash);
    this.place.set(now);
    if (now.site !== before.site) scrollTo(0, 0);
    if (now.split !== before.split || now.build !== before.build) void this.ask();
  }

  go(action: Action): void {
    const open = this.site();
    if (action.level !== undefined && open) return this.setSite(open.site, { ...open.setting, level: action.level });
    location.hash = toHash({ ...this.place(), ...action });
  }

  /** Answers can overtake each other, so only the newest one is shown. */
  async ask(): Promise<boolean> {
    const mine = ++this.asked;
    this.busy.set(true);
    try {
      const result = await judge(this.question());
      if (mine !== this.asked) return false;
      this.result.set(result);
      this.error.set('');
      return true;
    } catch (e) {
      if (mine === this.asked) this.error.set((e as Error).message);
      return false;
    } finally {
      if (mine === this.asked) this.busy.set(false);
    }
  }

  private askSoon(): void {
    clearTimeout(this.timer);
    this.asked++; // an answer still on its way is already out of date
    this.timer = window.setTimeout(() => void this.ask(), 250);
  }

  setSite(name: string, setting: Setting): void {
    this.settings.update(s => ({ ...s, [name]: setting }));
    this.askSoon();
  }

  setRule(key: keyof Rules, value: number | null): void {
    const [low, high] = LIMITS[key];
    this.typedRules.update(r => ({ ...r, [key]: value }));
    if (value === null || !(value >= low && value <= high) || (low === 1 && !Number.isInteger(value))) {
      this.ruleProblem.set(`Write a ${low === 1 ? 'whole ' : ''}number from ${low} to ${high.toLocaleString('en-US')}. Until then the old rule counts.`);
      return;
    }
    this.ruleProblem.set('');
    this.rules.update(r => ({ ...r, [key]: value }));
    this.askSoon();
  }

  async useOwn(own: { csv: string; name: string; level: number }): Promise<void> {
    const before = { own: this.own(), settings: this.settings() };
    this.own.set(own);
    this.settings.set({});
    if (await this.ask()) {
      this.ownOpen.set(false);
      this.go({ site: null });
      scrollTo(0, 0);
    } else {
      this.own.set(before.own);
      this.settings.set(before.settings);
    }
  }

  reset(): void {
    clearTimeout(this.timer);
    this.own.set(null);
    this.settings.set({});
    this.rules.set({ ...RULES });
    this.typedRules.set({ ...RULES });
    this.ownOpen.set(false);
    this.ruleProblem.set('');
    this.error.set('');
    const start = { site: null, split: 'wafers', build: 'rc1' } as const;
    this.place.set(start);
    location.hash = toHash(start);
    void this.ask();
  }
}
