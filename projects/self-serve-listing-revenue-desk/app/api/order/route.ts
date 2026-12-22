import { parseOrder, placeOrder, snapshot } from "@/lib/store";
export async function POST(req: Request) {
  const order = parseOrder(await req.json().catch(() => null));
  if (typeof order === "string") return Response.json({ error: order }, { status: 400 });
  const sub = placeOrder(order);
  return Response.json({ sub, snapshot: snapshot() }, { status: 201 });
}
