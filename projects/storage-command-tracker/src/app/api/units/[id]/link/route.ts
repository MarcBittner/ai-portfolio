import { setLink } from "@/lib/fleet";
import { fleet, handle, view } from "@/lib/store";

export const POST = (req: Request, { params }: { params: Promise<{ id: string }> }) =>
  handle(async () => {
    const body = await req.json();
    setLink(fleet(), (await params).id, body?.link);
    return view(fleet());
  });
