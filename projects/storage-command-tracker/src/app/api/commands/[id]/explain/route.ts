import { explain, gateway } from "@/lib/explain";
import { findCommand } from "@/lib/fleet";
import { fleet, handle } from "@/lib/store";

export const POST = (req: Request, { params }: { params: Promise<{ id: string }> }) =>
  handle(async () => {
    const command = findCommand(fleet(), (await params).id);
    const url = process.env.LLM_GATEWAY_URL;
    const visitor = req.headers.get("x-visitor-id") ?? "";
    return explain(command, url ? gateway(url, visitor) : null);
  });
