export const fail = (status: number, error: string) => Response.json({ error }, { status });

export async function body(req: Request): Promise<Record<string, unknown>> {
  const data = await req.json().catch(() => null);
  return data && typeof data === "object" ? data : {};
}

export const noteFrom = (value: unknown) => (typeof value === "string" ? value.trim().slice(0, 500) : "");
