import Chip from "@mui/material/Chip";
import { healthColor } from "../format";

export default function HealthPill({ score, label }: { score: number; label: string }) {
  return <Chip size="small" color={healthColor(label)} variant="outlined" label={`${score} · ${label}`} aria-label={`Health ${score} of 100, ${label}`} />;
}
