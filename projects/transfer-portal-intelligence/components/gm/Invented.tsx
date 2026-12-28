import { Badge } from "@/components/kit/ui";
import { SCHOOL } from "@/lib/gm";

/** Said once, at the top of every screen of the general manager. */
export function Invented() {
  return <p className="flex max-w-none items-start gap-2 text-[14px] text-muted"><Badge kind="sample">Invented</Badge><span>{SCHOOL.name} is an invented program. Its players, their pay and every contract are made up.</span></p>;
}
