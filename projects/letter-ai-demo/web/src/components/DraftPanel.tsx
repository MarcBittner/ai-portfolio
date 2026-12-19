import ContentCopyIcon from "@mui/icons-material/ContentCopy";
import StopIcon from "@mui/icons-material/Stop";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Checkbox from "@mui/material/Checkbox";
import FormControlLabel from "@mui/material/FormControlLabel";
import MenuItem from "@mui/material/MenuItem";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Tooltip from "@mui/material/Tooltip";
import Typography from "@mui/material/Typography";
import { useEffect, useState } from "react";
import { useAppDispatch, useAppSelector } from "../store";
import { useDealsQuery } from "../store/api";
import { draft, ui } from "../store/slices";
import { runDraft, stopStream } from "../store/streams";

export default function DraftPanel({ assetId }: { assetId: string }) {
  const dispatch = useAppDispatch();
  const deals = useDealsQuery();
  const d = useAppSelector((s) => s.draft);
  const [dealId, setDealId] = useState("D-104");
  const [invent, setInvent] = useState(false);
  const mine = d.assetId === assetId;
  const status = mine ? d.status : "idle";

  useEffect(() => () => stopStream("draft"), [assetId]);

  const final = mine ? d.final : null;
  const bad = final?.filter((s) => s.status === "unsupported").length ?? 0;
  const copy = async () => {
    const text = (final ?? []).map((s) => s.text).join(" ");
    try {
      await navigator.clipboard.writeText(text);
      dispatch(ui.actions.toast({ severity: "success", message: "Draft copied." }));
    } catch {
      dispatch(ui.actions.toast({ severity: "warning", message: "Your browser blocked copying. Select the text and copy it by hand." }));
    }
  };

  return (
    <Box component="section" aria-labelledby="draft-h" sx={{ mt: 2.5 }}>
      <Typography id="draft-h" variant="subtitle1" component="h3" sx={{ fontWeight: 700, mb: 1 }}>
        Tailor for a deal
      </Typography>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1} alignItems={{ sm: "center" }}>
        <TextField select size="small" label="Deal" value={dealId} onChange={(e) => setDealId(e.target.value)} sx={{ minWidth: 230 }} inputProps={{ "data-testid": "draft-deal" }} disabled={status === "streaming"}>
          {(deals.data?.items ?? [{ id: "D-104", account: "Northgate Freight" }]).map((x) => (
            <MenuItem key={x.id} value={x.id}>
              {x.account}
            </MenuItem>
          ))}
        </TextField>
        {status === "streaming" ? (
          <Button variant="outlined" color="inherit" startIcon={<StopIcon />} onClick={() => stopStream("draft")}>
            Stop
          </Button>
        ) : (
          <Button variant="contained" onClick={() => dispatch(runDraft(assetId, dealId, invent))} data-testid="draft-go">
            {status === "done" ? "Draft again" : "Draft an email"}
          </Button>
        )}
      </Stack>
      <Tooltip title="The writer slips in one claim that is not in the asset. The check should flag it.">
        <FormControlLabel control={<Checkbox size="small" checked={invent} onChange={(e) => setInvent(e.target.checked)} inputProps={{ "data-testid": "draft-invent" } as object} />} label={<Typography variant="body2">Show the check: add a claim the asset does not support</Typography>} />
      </Tooltip>

      <Box role="region" aria-label="Email draft" aria-busy={status === "streaming"} sx={{ mt: 1 }} data-testid="draft-text">
        {status === "streaming" && (
          <Typography variant="body2" className="caret" sx={{ lineHeight: 1.6 }}>
            {d.live.map((s) => s.text).join("")}
          </Typography>
        )}
        {final && (
          <Stack spacing={0.75}>
            {final.map((s, i) => (
              <Typography key={i} variant="body2" data-status={s.status} sx={{ lineHeight: 1.6, ...(s.status === "unsupported" ? { bgcolor: "warning.main", color: "warning.contrastText", px: 1, borderRadius: 1, fontWeight: 600 } : {}) }}>
                {s.text}
                {s.status === "unsupported" && " (no source in this asset)"}
              </Typography>
            ))}
          </Stack>
        )}
        {status === "error" && <Alert severity="error">{d.error}</Alert>}
      </Box>
      {final && (
        <Stack direction="row" spacing={1} alignItems="center" sx={{ mt: 1.5 }} flexWrap="wrap" useFlexGap>
          {bad > 0 && (
            <Alert severity="warning" sx={{ flex: 1, minWidth: 220 }} action={<Button color="inherit" size="small" onClick={() => dispatch(draft.actions.removeUnsupported())} data-testid="draft-remove">Remove {bad}</Button>} data-testid="draft-flag">
              {bad} sentence{bad > 1 ? "s" : ""} could not be traced to the asset.
            </Alert>
          )}
          {bad === 0 && (
            <Typography variant="caption" color="text.secondary" data-testid="draft-clean">
              Every claim sentence matches a fact in the asset.
            </Typography>
          )}
          <Button size="small" startIcon={<ContentCopyIcon />} onClick={copy}>
            Copy
          </Button>
        </Stack>
      )}
    </Box>
  );
}
