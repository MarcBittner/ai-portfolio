import { runEval } from "@/lib/evalrun";
import { VARIANTS } from "@/lib/extract";
import { guard } from "@/lib/http";
import { HttpError } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET(req: Request) {
  return guard(() => {
    const variant = new URL(req.url).searchParams.get("variant") ?? "full";
    if (!Object.hasOwn(VARIANTS, variant)) throw new HttpError(422, "unknown variant");
    return { ...runEval(variant), variants: Object.keys(VARIANTS) };
  });
}
