import { writeBatch, orm, deploysT, flagsT } from "./db.ts";
import { FLAG_KEY, NOW0, ROLLOUT_HOUR, SEED_START, HOUR } from "./model.ts";
import { generateHour, SEED_FLAG } from "./gen.ts";

export function seed() {
  for (let h = SEED_START; h < NOW0; h += HOUR) {
    const rows = generateHour(h, SEED_FLAG);
    rows.sort((a, b) => a.ts - b.ts);
    writeBatch(rows);
  }
  orm.insert(deploysT).values([
    { ts: SEED_START + 3 * 86400 + 10 * 3600, release: "2.40.3", note: "Sync engine fixes" },
    { ts: ROLLOUT_HOUR - 8 * 60, release: "2.41.0", note: "New checkout widget (flag checkout-v2 on for 100%)" },
  ]).run();
  orm.insert(flagsT).values({ key: FLAG_KEY, on: 1, excludeDevices: "", note: "Checkout widget v2" }).run();
}
