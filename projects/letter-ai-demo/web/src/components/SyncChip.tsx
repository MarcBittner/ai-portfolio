import SyncIcon from "@mui/icons-material/Sync";
import Chip from "@mui/material/Chip";
import Tooltip from "@mui/material/Tooltip";
import { ago } from "../format";
import { useNow, useSync } from "./hooks";

export default function SyncChip({ url, fetching }: { url: string; fetching: boolean }) {
  const sync = useSync(url);
  const now = useNow();
  const how = sync?.kind === "revalidated" ? "checked, not modified (304)" : "fetched";
  const label = fetching ? "Checking for changes…" : sync ? `Synced ${ago(now - sync.at)}, ${how}` : "Loaded from cache";
  return (
    <Tooltip title="The list is cached in the browser. After 20 seconds it is checked again with an ETag; if nothing changed the server answers 304 with no body.">
      <Chip size="small" variant="outlined" icon={<SyncIcon fontSize="small" />} label={label} data-testid="sync-chip" />
    </Tooltip>
  );
}
