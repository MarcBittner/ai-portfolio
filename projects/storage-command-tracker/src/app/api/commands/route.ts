import { send } from "@/lib/fleet";
import { fleet, handle, view } from "@/lib/store";

export const POST = (req: Request) =>
  handle(async () => {
    const body = await req.json();
    const { command, replayed } = send(fleet(), body ?? {}, req.headers.get("idempotency-key") ?? "");
    return { ...view(fleet()), commandId: command.id, replayed };
  });
