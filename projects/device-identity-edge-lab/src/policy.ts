export type Browser = "safari" | "firefox" | "chrome" | "brave" | "ios-webview" | "android-webview";
export type Mode = "third-party" | "first-party-js" | "proxy-first-party" | "proxy-chips";
export type Store = "cookie" | "localStorage" | "indexedDB";

export const BROWSERS: Browser[] = ["safari", "firefox", "chrome", "brave", "ios-webview", "android-webview"];
export const MODES: Mode[] = ["third-party", "first-party-js", "proxy-first-party", "proxy-chips"];

export interface Policy {
  /** days an identifier written to this store survives without a rewrite; 0 = unusable, Infinity = no cap */
  ttl: Record<Store, number>;
  note: string;
}

export type Rules = Record<Browser, Record<Mode, Policy>>;

const NONE = { cookie: 0, localStorage: 0, indexedDB: 0 };

/**
 * Modelled policy table. It encodes publicly documented behaviour (ITP 7-day caps,
 * ETP/dFPI partitioning, CHIPS, Brave script-cookie cap) as editable numbers; it is not
 * measured from real browser builds.
 */
export function baselineRules(): Rules {
  const p = (cookie: number, ls: number, idb: number, note: string): Policy => ({
    ttl: { cookie, localStorage: ls, indexedDB: idb },
    note,
  });
  const inf = Infinity;
  return {
    safari: {
      "third-party": p(0, 0, 0, "ITP blocks third-party cookies; storage is partitioned per site"),
      "first-party-js": p(7, 7, 7, "ITP caps script-written cookies and script-writable storage at 7 days"),
      "proxy-first-party": p(400, 7, 7, "Server Set-Cookie from the site's own IP keeps its lifetime; script storage stays capped"),
      "proxy-chips": p(400, 7, 7, "Partitioned is accepted but adds nothing in a first-party context"),
    },
    firefox: {
      "third-party": p(0, 0, 0, "ETP / dFPI partitions third-party state per top-level site"),
      "first-party-js": p(400, inf, inf, "No script-storage cap"),
      "proxy-first-party": p(400, inf, inf, "First-party Set-Cookie"),
      "proxy-chips": p(400, inf, inf, "Partitioned cookie in a first-party context behaves as first-party"),
    },
    chrome: {
      "third-party": p(30, 30, 30, "Third-party cookies still allowed but user-controlled; assume 30 days of retention"),
      "first-party-js": p(400, inf, inf, "400-day cookie cap"),
      "proxy-first-party": p(400, inf, inf, "First-party Set-Cookie"),
      "proxy-chips": p(400, inf, inf, "CHIPS: survives where third-party cookies are off, keyed to the embedding site"),
    },
    brave: {
      "third-party": p(0, 0, 0, "Shields blocks third-party cookies and storage"),
      "first-party-js": p(7, inf, inf, "Script-written cookies capped at 7 days"),
      "proxy-first-party": p(180, inf, inf, "Server-set cookies kept for up to 6 months"),
      "proxy-chips": p(180, inf, inf, "Same as first-party Set-Cookie"),
    },
    "ios-webview": {
      "third-party": p(0, 0, 0, "WKWebView applies ITP; no cross-app state"),
      "first-party-js": p(7, 7, 7, "ITP caps apply inside the app"),
      "proxy-first-party": p(400, 7, 7, "Server cookie survives, script storage capped"),
      "proxy-chips": p(400, 7, 7, "Same as proxy-first-party"),
    },
    "android-webview": {
      "third-party": p(0, 0, 0, "CookieManager third-party cookies are off by default"),
      "first-party-js": p(400, inf, inf, "Cookies and storage persist until the app clears them"),
      "proxy-first-party": p(400, inf, inf, "First-party Set-Cookie"),
      "proxy-chips": p(400, inf, inf, "First-party Set-Cookie"),
    },
  };
}

export interface Scenario {
  id: string;
  title: string;
  apply: (r: Rules) => Rules;
}

function clone(r: Rules): Rules {
  const out = {} as Rules;
  for (const b of BROWSERS) {
    out[b] = {} as Rules[Browser];
    for (const m of MODES) out[b][m] = { ttl: { ...r[b][m].ttl }, note: r[b][m].note };
  }
  return out;
}

export const SCENARIOS: Scenario[] = [
  { id: "baseline", title: "Today's rules", apply: (r) => r },
  {
    id: "safari-server-cookie-cap",
    title: "Safari caps server-set cookies at 3 days when the proxy is not same-IP",
    apply: (r) => {
      const o = clone(r);
      for (const b of ["safari", "ios-webview"] as Browser[])
        for (const m of ["proxy-first-party", "proxy-chips"] as Mode[]) o[b][m].ttl.cookie = 3;
      return o;
    },
  },
  {
    id: "brave-server-cookie-cap",
    title: "Brave shortens server-set cookies to 7 days",
    apply: (r) => {
      const o = clone(r);
      for (const m of ["proxy-first-party", "proxy-chips"] as Mode[]) o.brave[m].ttl.cookie = 7;
      return o;
    },
  },
  {
    id: "chrome-third-party-off",
    title: "Chrome turns third-party cookies off",
    apply: (r) => {
      const o = clone(r);
      o.chrome["third-party"] = { ttl: { ...NONE }, note: "third-party cookies off" };
      return o;
    },
  },
];

export function scenarioRules(id: string): Rules | null {
  const s = SCENARIOS.find((x) => x.id === id);
  return s ? s.apply(baselineRules()) : null;
}
