import { impacts } from "@/lib/attribution";
import { scorecard } from "@/lib/delivery";
import { samples } from "@/lib/traffic";

export const dynamic = "force-static";

export function GET() {
  return Response.json({ releases: impacts(samples()), teams: scorecard() });
}
