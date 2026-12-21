import { HttpError } from "./access";

export async function jsonBody(req: Request): Promise<Record<string, unknown>> {
  try {
    const b = await req.json();
    return b && typeof b === "object" ? (b as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

export function guard(fn: () => unknown | Promise<unknown>): Promise<Response> {
  return Promise.resolve()
    .then(fn)
    .then((out) => Response.json(out))
    .catch((e: unknown) => {
      if (e instanceof HttpError) return Response.json({ detail: e.message }, { status: e.status });
      return Response.json({ detail: (e as Error).message ?? "internal error" }, { status: 500 });
    });
}
