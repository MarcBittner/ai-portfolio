import { body, failure } from "@/lib/http";
import { store } from "@/lib/store";

export async function POST(req: Request) {
  try {
    const { revision } = await body(req);
    const result = store().publish(revision);
    return Response.json(result, { status: result.created ? 201 : 200 });
  } catch (err) {
    return failure(err);
  }
}
