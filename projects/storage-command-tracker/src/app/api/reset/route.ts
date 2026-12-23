import { handle, reset, view } from "@/lib/store";

export const POST = () => handle(() => view(reset()));
