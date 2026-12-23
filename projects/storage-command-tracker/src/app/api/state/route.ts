import { fleet, handle, view } from "@/lib/store";

export const dynamic = "force-dynamic";
export const GET = () => handle(() => view(fleet()));
