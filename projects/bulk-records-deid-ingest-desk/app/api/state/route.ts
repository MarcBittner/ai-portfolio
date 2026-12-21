import { guard } from "@/lib/http";
import { platform, snapshot } from "@/lib/state";

export const dynamic = "force-dynamic";

export function GET() {
  return guard(() => snapshot(platform()));
}
