import { reset, snapshot } from "@/lib/store";
export function POST() {
  reset();
  return Response.json(snapshot());
}
