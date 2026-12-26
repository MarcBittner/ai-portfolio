import { cookies } from "next/headers";
import { Refused, act, isApp, isWorkspaceId, view, type Body } from "@/lib/desk";

export async function POST(req: Request) {
  const say = (status: number, error: string) => Response.json({ error }, { status });
  const ws = (await cookies()).get("desk")?.value;
  if (!isWorkspaceId(ws)) return say(409, "This browser did not keep the desk's cookie. Allow cookies for this page and reload it.");
  let body: Body & { app?: unknown };
  try {
    const text = await req.text();
    if (text.length > 100_000) return say(422, "The text is too long.");
    body = JSON.parse(text);
    if (!body || typeof body !== "object") throw new Error();
  } catch {
    return say(422, "The request was not readable.");
  }
  if (!isApp(body.app)) return say(422, "Unknown client app.");
  try {
    let status = 200;
    let notice = "";
    let error = "";
    try {
      ({ status, notice } = await act(ws, body.app, body));
    } catch (e) {
      if (!(e instanceof Refused)) throw e;
      status = e.status;
      error = e.message;
    }
    return Response.json({ desk: await view(ws, body.app), ...(error ? { error } : { notice }) }, { status });
  } catch (e) {
    console.error(JSON.stringify({ event: "desk.failed", code: (e as { code?: string }).code ?? (e as Error).name }));
    return say(409, "The desk could not finish this. Reload the page to see where it stands, then try again.");
  }
}
