import { Desk } from "@/components/desk.tsx";
import { nightState } from "@/pipeline/night.ts";
import { db } from "@/server/http.ts";
import { freshStart } from "@/server/visitors.ts";
import { choicesForNew, gateway } from "@/server/model.ts";

export const dynamic = "force-dynamic";

export default async function Page() {
  await freshStart(db());
  return <Desk initial={await nightState(db())} model={{ on: gateway() !== "", ...choicesForNew() }} />;
}
