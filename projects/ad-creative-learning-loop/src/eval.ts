import { newSession, review, runBatch, trend, writeBatch } from "./agent.ts";
import { CHANNELS, type ChannelId } from "./brand.ts";

export async function loopGain(ch: ChannelId, rounds: number, approve: boolean): Promise<{ first: number; last: number }> {
  const s = newSession();
  for (let i = 0; i < rounds; i++) {
    await writeBatch(s, ch, { useModel: false, visitor: "eval" });
    runBatch(s, ch);
    if (approve) for (const l of s.lessons) if (l.status === "proposed") review(s, l.id, "approved");
  }
  const t = trend(s, ch);
  return { first: t[0].mean, last: t[t.length - 1].mean };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  for (const c of CHANNELS) {
    const on = await loopGain(c.id, 5, true);
    const off = await loopGain(c.id, 5, false);
    const pct = (x: number) => `${(x * 100).toFixed(3)}%`;
    console.log(`${c.name.padEnd(24)} batch 1 ${pct(on.first)} -> batch 5 with lessons ${pct(on.last)} | without lessons ${pct(off.last)}`);
  }
}
