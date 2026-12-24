import { Refused } from "./requests";

export async function handle(work: () => Promise<unknown>) {
  const headers = { "Cache-Control": "private, no-store" };
  try {
    return Response.json(await work(), { headers });
  } catch (error) {
    if (error instanceof Refused) return Response.json({ error: error.message }, { status: error.status, headers });
    console.error(error);
    return Response.json({ error: "The warehouse did not answer. Try again." }, { status: 424, headers });
  }
}
