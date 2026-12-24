import type { WriterRequest } from "@/pipeline/writer.ts";
import { answerStored } from "@/pipeline/writer-endpoint.ts";
import { db, jsonBody } from "@/server/http.ts";

const WAIT_MS = Number(process.env.WRITER_WAIT_MS ?? 900);

/** The writer of the demo: answers from stored files, or refuses while it is "down". */
export async function POST(req: Request) {
  try {
    const { status, body } = await answerStored(db(), (await jsonBody(req)) as unknown as WriterRequest, WAIT_MS);
    return Response.json(body, { status });
  } catch {
    return Response.json({ error: "The request could not be read." }, { status: 422 });
  }
}
