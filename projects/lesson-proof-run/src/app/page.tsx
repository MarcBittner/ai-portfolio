import { Desk } from "@/components/desk.tsx";
import { nightState } from "@/pipeline/night.ts";
import { db } from "@/server/http.ts";
import { choicesForNew, gateway } from "@/server/model.ts";

export const dynamic = "force-dynamic";

export default async function Page() {
  return <Desk initial={await nightState(db())} model={{ on: gateway() !== "", ...choicesForNew() }} />;
}
