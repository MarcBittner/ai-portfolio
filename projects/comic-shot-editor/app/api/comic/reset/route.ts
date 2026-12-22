import { store } from "@/lib/store";

export function POST() {
  return Response.json(store().reset());
}
