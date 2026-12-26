/** One Idempotency-Key per attempt at a batch.
 *
 * Two presses of the same button must reach the server under one key, so a repeat
 * cannot submit the same claims twice. The key belongs to the attempt, not to the
 * batch: a batch keeps its row while the claims it held are still open, and working
 * it again once those are corrected is a new attempt that has to be allowed through.
 */
export function batchKeys(stamp: () => number = Date.now) {
  const live = new Map<string, string>();
  return {
    /** The key for this press. The same key while a press is still in flight. */
    take(name: string): string {
      const found = live.get(name);
      if (found) return found;
      const fresh = `${name}:${stamp()}`;
      live.set(name, fresh);
      return fresh;
    },
    /** The attempt has answered. The next press is a new attempt. */
    done(name: string): void {
      live.delete(name);
    },
    /** Sample data was rebuilt: no attempt is in flight. */
    clear(): void {
      live.clear();
    },
  };
}
