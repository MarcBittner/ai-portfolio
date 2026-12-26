import { cookies } from "next/headers";
import { randomUUID } from "node:crypto";
import { isApp, isWorkspaceId, view } from "@/lib/desk";
import { DeskPage } from "./desk-page";

export const dynamic = "force-dynamic";

export default async function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  const q = await searchParams;
  const app = isApp(q.app) ? q.app : "sleep";
  const cookie = (await cookies()).get("desk")?.value;
  const desk = await view(isWorkspaceId(cookie) ? cookie : randomUUID(), app);
  return <DeskPage key={app} first={desk} patient={typeof q.patient === "string" ? q.patient : ""} />;
}
