// Browser SDK. Served to the page as JavaScript (types stripped by the server). Erasable TypeScript only.
export interface StoreReading {
  store: "cookie" | "localStorage" | "indexedDB" | "server-cookie";
  ok: boolean;
  id: string | null;
  error?: string;
}

export interface IdentityReport {
  id: string;
  source: string;
  isNew: boolean;
  persistence: "full" | "degraded" | "none";
  stores: StoreReading[];
  userAgentFamily: string;
  ms: number;
}

const KEY = "_sdk_did";
const ID_RE = /^did_[a-z0-9]{16,32}$/;

function mint(): string {
  const b = new Uint8Array(10);
  crypto.getRandomValues(b);
  return "did_" + Array.from(b, (x) => x.toString(36).padStart(2, "0")).join("").slice(0, 20);
}

function readCookie(): string | null {
  const m = document.cookie.split("; ").find((c) => c.startsWith(KEY + "="));
  return m ? m.slice(KEY.length + 1) : null;
}

function idb<T>(run: (db: IDBDatabase) => Promise<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open("sdk-identity", 1);
    open.onupgradeneeded = () => open.result.createObjectStore("kv");
    open.onerror = () => reject(open.error);
    open.onsuccess = () => run(open.result).then(resolve, reject).finally(() => open.result.close());
  });
}

const req = <T>(r: IDBRequest<T>) =>
  new Promise<T>((res, rej) => {
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });

function family(): string {
  const ua = navigator.userAgent;
  if ((navigator as unknown as { brave?: unknown }).brave) return "brave";
  if (/; wv\)|WebView/.test(ua)) return "android-webview";
  if (/iPhone|iPad/.test(ua) && !/Safari\//.test(ua)) return "ios-webview";
  if (/Firefox\//.test(ua)) return "firefox";
  if (/Chrome\//.test(ua)) return "chrome";
  if (/Safari\//.test(ua)) return "safari";
  return "unknown";
}

export async function identify(base: string, opts: { chips?: boolean } = {}): Promise<IdentityReport> {
  const t0 = performance.now();
  const stores: StoreReading[] = [];
  const read = async (store: StoreReading["store"], f: () => Promise<string | null> | string | null) => {
    try {
      const v = await f();
      stores.push({ store, ok: true, id: v && ID_RE.test(v) ? v : null });
    } catch (e) {
      stores.push({ store, ok: false, id: null, error: String(e) });
    }
  };
  await read("cookie", readCookie);
  await read("localStorage", () => localStorage.getItem(KEY));
  await read("indexedDB", () => idb((db) => req(db.transaction("kv").objectStore("kv").get(KEY)) as Promise<string | null>));

  const local = stores.map((s) => s.id).filter((x): x is string => !!x);
  const hint = local[0] ?? "";
  let serverId: string | null = null;
  try {
    const r = await fetch(`${base}/identify?mode=${opts.chips ? "chips" : "first-party"}&hint=${encodeURIComponent(hint)}`, { credentials: "include" });
    const j = (await r.json()) as { id: string };
    serverId = ID_RE.test(j.id) ? j.id : null;
    stores.push({ store: "server-cookie", ok: true, id: serverId });
  } catch (e) {
    stores.push({ store: "server-cookie", ok: false, id: null, error: String(e) });
  }

  const id = serverId ?? local[0] ?? mint();
  const source = serverId && serverId === local[0] ? "server cookie + local stores agree" : serverId ? "server cookie" : local[0] ? "local store" : "minted";

  const writes: Array<Promise<void>> = [
    Promise.resolve().then(() => {
      document.cookie = `${KEY}=${id}; Max-Age=${60 * 60 * 24 * 400}; Path=/; SameSite=Lax; Secure`;
    }),
    Promise.resolve().then(() => localStorage.setItem(KEY, id)),
    idb((db) => req(db.transaction("kv", "readwrite").objectStore("kv").put(id, KEY)).then(() => undefined)),
  ];
  const results = await Promise.allSettled(writes);
  const durable = results.filter((r) => r.status === "fulfilled").length + (serverId ? 1 : 0);

  return {
    id,
    source,
    isNew: local.length === 0 && !serverId,
    persistence: durable >= 3 ? "full" : durable >= 1 ? "degraded" : "none",
    stores,
    userAgentFamily: family(),
    ms: Math.round(performance.now() - t0),
  };
}
