export const dynamic = "force-dynamic";

export function GET() {
  return Response.json({ status: "ok", version: "0.1.0" });
}
