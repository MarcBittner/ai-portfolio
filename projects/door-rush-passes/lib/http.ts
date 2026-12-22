export const nightId = (v: unknown) => (typeof v === "string" && /^web-[a-z0-9-]{8,40}$/.test(v) ? v : null);
export const bad = (error: string) => Response.json({ error }, { status: 400 });
export const body = (req: Request) => req.json().catch(() => ({})) as Promise<Record<string, unknown>>;
