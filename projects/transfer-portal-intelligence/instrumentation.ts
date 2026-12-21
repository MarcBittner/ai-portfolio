export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const { ensureSeeded } = await import("./lib/seed");
  const { evict } = await import("./lib/state");
  const boot = async (n: number) => {
    try {
      const r = await ensureSeeded();
      if (r.seeded) console.log(`seeded in ${r.ms} ms`);
      await evict(true);
    } catch (e) {
      console.error("startup:", e instanceof Error ? e.message : e);
      if (n < 60) setTimeout(() => void boot(n + 1), 5000);
    }
  };
  void boot(0);
  setInterval(() => void evict(true).catch(() => {}), 10 * 60 * 1000).unref();
}
