import { advance } from "@/lib/fleet";
import { fleet, handle, view } from "@/lib/store";

export const POST = () =>
  handle(() => {
    advance(fleet(), 10);
    return view(fleet());
  });
