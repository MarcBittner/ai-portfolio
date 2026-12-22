import { snapshot } from "@/lib/store";
export const dynamic = "force-dynamic";
export const GET = () => Response.json(snapshot());
