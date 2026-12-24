export function env(name: string, fallback?: string): string {
  const v = process.env[name] ?? fallback;
  if (v === undefined) throw new Error(`${name} is not set`);
  return v;
}
export const GATEWAYS = ["A", "B"] as const;
export const gatewayUrls = () => Object.fromEntries(GATEWAYS.map((g, i) => [g, env(`GATEWAY_${g}_URL`, `http://127.0.0.1:${4101 + i}`)])) as Record<string, string>;
export function onStop(stop: () => Promise<void>) {
  let once = false;
  for (const s of ["SIGTERM", "SIGINT"] as const) process.on(s, () => {
    if (once) return;
    once = true;
    setTimeout(() => process.exit(0), 4000).unref();
    stop().catch(() => {}).finally(() => process.exit(0));
  });
}
