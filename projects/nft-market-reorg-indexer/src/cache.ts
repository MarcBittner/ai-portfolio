import { createClient } from 'redis'

/** Entries are keyed by an index generation, so a new block or rollback retires them all at once. */
export async function openCache(url: string) {
  const redis = createClient({ url })
  redis.on('error', e => console.error('redis', e.message))
  await redis.connect()
  return {
    hits: 0,
    misses: 0,
    bump: () => redis.incr('generation'),
    async through<T>(key: string, load: () => Promise<T>): Promise<{ value: T; cache: 'hit' | 'miss' }> {
      const full = `q:${(await redis.get('generation')) ?? 0}:${key}`
      const found = await redis.get(full)
      if (found) { this.hits++; return { value: JSON.parse(found) as T, cache: 'hit' } }
      const value = await load()
      await redis.set(full, JSON.stringify(value), { EX: 30 })
      this.misses++
      return { value, cache: 'miss' }
    },
    close: () => redis.quit(),
  }
}
export type Cache = Awaited<ReturnType<typeof openCache>>
