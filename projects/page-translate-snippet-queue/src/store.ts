import { Redis } from "ioredis";
import type { Lang } from "./phrases.ts";

export type Tr = { text: string; provider: string; status: "done" | "edited" | "failed"; attempts: number; error?: string };

export const redis = new Redis(process.env.REDIS_URL ?? "redis://127.0.0.1:6379", { maxRetriesPerRequest: null });

export const addPhrase = async (id: string, text: string, page: string) => {
  const added = await redis.hsetnx("phrases", id, JSON.stringify({ text, page, at: Date.now() }));
  return added === 1;
};
export const allPhrases = async (): Promise<{ id: string; text: string; page: string }[]> => {
  const h = await redis.hgetall("phrases");
  return Object.entries(h)
    .map(([id, v]) => ({ id, ...JSON.parse(v) }))
    .sort((a, b) => a.at - b.at);
};
export const getTr = async (lang: Lang, id: string): Promise<Tr | null> => {
  const v = await redis.hget(`tr:${lang}`, id);
  return v ? JSON.parse(v) : null;
};
export const setTr = (lang: Lang, id: string, t: Tr) => redis.hset(`tr:${lang}`, id, JSON.stringify(t));
export const allTr = async (lang: Lang): Promise<Record<string, Tr>> => {
  const h = await redis.hgetall(`tr:${lang}`);
  return Object.fromEntries(Object.entries(h).map(([k, v]) => [k, JSON.parse(v)]));
};
export const pushFeed = async (line: string) => {
  await redis.lpush("feed", JSON.stringify({ at: Date.now(), line }));
  await redis.ltrim("feed", 0, 29);
};
export const feed = async () => (await redis.lrange("feed", 0, 29)).map((s) => JSON.parse(s));
export const getFaults = async () => ({
  slowFirstTry: (await redis.get("fault:slow")) === "1",
  dropsPlaceholders: (await redis.get("fault:ph")) === "1",
});
