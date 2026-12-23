import { checkUnit } from "@/lib/fleet";
import { fleet, handle, view } from "@/lib/store";

export const POST = (_: Request, { params }: { params: Promise<{ id: string }> }) =>
  handle(async () => {
    checkUnit(fleet(), (await params).id);
    return view(fleet());
  });
