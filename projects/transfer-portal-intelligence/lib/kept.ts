import { admin } from "./db";

const near = new Map<string, unknown>();
/** An answer the model gave before. The key holds everything it was made from, so changed data never meets an old sentence. */
export async function kept<T>(key: string): Promise<T | null> {
  if (near.has(key)) return near.get(key) as T;
  const { data } = await admin().from("kept").select("data").eq("key", key.slice(0, 1190)).maybeSingle();
  if (!data) return null;
  near.set(key, data.data);
  return data.data as T;
}
export async function keep(key: string, value: unknown): Promise<void> {
  if (near.size > 800) near.clear();
  near.set(key, value);
  const { error } = await admin().from("kept").upsert({ key: key.slice(0, 1190), data: value }, { onConflict: "key" });
  if (error) console.error("keep:", error.message);
}
