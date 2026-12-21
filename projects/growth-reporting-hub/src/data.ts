export const CHANNELS = ["Meta", "Google", "AppLovin", "TikTok"] as const;
export type Channel = (typeof CHANNELS)[number];

export interface Client { id: string; name: string; apps: App[] }
export interface App { id: string; name: string; store: "iOS" | "Android"; clientId: string }
export interface Row {
  date: string; clientId: string; appId: string; channel: Channel; creativeId: string;
  spend: number; impressions: number; clicks: number; installs: number; trials: number; subs: number; revenue: number;
}

export const CLIENTS: Client[] = [
  { id: "c1", name: "Brightleaf Studios", apps: [] },
  { id: "c2", name: "Northpeak Games", apps: [] },
];
export const APPS: App[] = [
  { id: "a1", name: "Sleep Tide (iOS)", store: "iOS", clientId: "c1" },
  { id: "a2", name: "Sleep Tide (Android)", store: "Android", clientId: "c1" },
  { id: "a3", name: "Rune Runner", store: "iOS", clientId: "c2" },
  { id: "a4", name: "Pocket Forge", store: "Android", clientId: "c2" },
];
for (const a of APPS) CLIENTS.find((c) => c.id === a.clientId)!.apps.push(a);

export const TODAY = "2026-12-14";
export const DAYS = 60;

function rng(seed: number) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function dayAt(offset: number): string {
  const d = new Date(`${TODAY}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() - (DAYS - 1) + offset);
  return d.toISOString().slice(0, 10);
}

export const CREATIVE_IDS = APPS.flatMap((a) => [1, 2, 3].map((n) => `${a.id}-cr${n}`));

export function generateRows(): Row[] {
  const rand = rng(20261214);
  const rows: Row[] = [];
  const chanCpi: Record<Channel, number> = { Meta: 3.1, Google: 3.8, AppLovin: 2.2, TikTok: 2.7 };
  const chanPay: Record<Channel, number> = { Meta: 0.1, Google: 0.14, AppLovin: 0.05, TikTok: 0.07 };
  for (let day = 0; day < DAYS; day++) {
    const dow = new Date(`${dayAt(day)}T00:00:00Z`).getUTCDay();
    const weekend = dow === 0 || dow === 6 ? 0.85 : 1;
    for (const app of APPS) {
      const appScale = 0.7 + (Number(app.id.slice(1)) % 3) * 0.35;
      for (const channel of CHANNELS) {
        for (const n of [1, 2, 3]) {
          const growth = 1 + day * 0.006;
          const spend = Math.round((55 + rand() * 25) * appScale * growth * weekend * (n === 1 ? 1.4 : n === 2 ? 1 : 0.6));
          const cpi = chanCpi[channel] * (0.85 + rand() * 0.3) * (n === 3 ? 1.35 : 1);
          const installs = Math.round(spend / cpi);
          const impressions = Math.round(installs * (60 + rand() * 40));
          const clicks = Math.round(impressions * (0.012 + rand() * 0.01));
          const trials = Math.round(installs * (0.28 + rand() * 0.06));
          const subs = Math.round(trials * (chanPay[channel] / 0.28) * (n === 3 ? 0.7 : 1));
          const revenue = Math.round(subs * (38 + rand() * 12));
          rows.push({ date: dayAt(day), clientId: app.clientId, appId: app.id, channel, creativeId: `${app.id}-cr${n}`, spend, impressions, clicks, installs, trials, subs, revenue });
        }
      }
    }
  }
  return rows;
}

export const ROWS = generateRows();
