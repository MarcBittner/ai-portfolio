import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import GppMaybeIcon from "@mui/icons-material/GppMaybe";
import StopIcon from "@mui/icons-material/Stop";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Checkbox from "@mui/material/Checkbox";
import Chip from "@mui/material/Chip";
import FormControlLabel from "@mui/material/FormControlLabel";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import { useEffect, useState } from "react";
import { shortDate } from "../format";
import { useAppDispatch, useAppSelector } from "../store";
import { ui } from "../store/slices";
import { runBrief, stopStream } from "../store/streams";
import type { Snippet } from "../types";

const KIND: Record<string, { label: string; color: "default" | "success" | "error" | "primary" | "info" }> = {
  header: { label: "Where it stands", color: "default" },
  good: { label: "Going well", color: "success" },
  risk: { label: "Risk", color: "error" },
  question: { label: "Ask", color: "info" },
  next: { label: "Next step", color: "primary" },
};

export default function Brief({ dealId, snippets, onCite }: { dealId: string; snippets: Snippet[]; onCite: (id: string) => void }) {
  const dispatch = useAppDispatch();
  const b = useAppSelector((s) => s.brief);
  const mine = b.dealId === dealId;
  const status = mine ? b.status : "idle";
  const [demoGuard, setDemoGuard] = useState(false);
  const by = new Map(snippets.map((s) => [s.id, s]));

  useEffect(() => () => stopStream("brief"), [dealId]);
  useEffect(() => {
    if (mine && b.status === "done") dispatch(ui.actions.announce(`Meeting brief ready: ${b.lines.length} lines${b.removed.length ? `, ${b.removed.length} unsupported removed` : ""}.`));
  }, [mine, b.status, b.lines.length, b.removed.length, dispatch]);

  const lines = mine ? b.lines : [];
  return (
    <Card component="section" aria-labelledby="brief-h">
      <CardContent>
        <Stack direction="row" alignItems="center" spacing={1} sx={{ mb: 1 }}>
          <AutoAwesomeIcon color="primary" fontSize="small" />
          <Typography id="brief-h" variant="h6" component="h2" sx={{ flex: 1 }}>
            Meeting brief
          </Typography>
          {status === "streaming" ? (
            <Button size="small" variant="outlined" color="inherit" startIcon={<StopIcon />} onClick={() => stopStream("brief")} data-testid="brief-stop">
              Stop
            </Button>
          ) : (
            <Button size="small" variant="contained" onClick={() => dispatch(runBrief(dealId, demoGuard))} data-testid="brief-go" id="brief-go">
              {status === "done" ? "Write it again" : "Prepare my brief"}
            </Button>
          )}
        </Stack>
        <FormControlLabel
          control={<Checkbox size="small" checked={demoGuard} onChange={(e) => setDemoGuard(e.target.checked)} disabled={status === "streaming"} inputProps={{ "data-testid": "guard-toggle" } as object} />}
          label={<Typography variant="body2">Show the guardrail: let the writer add two claims it cannot source</Typography>}
          sx={{ mb: 1 }}
        />
        <Box role="region" aria-label="Brief text" aria-busy={status === "streaming"} data-testid="brief-text" sx={{ minHeight: 120 }}>
          {status === "idle" && (
            <Typography variant="body2" color="text.secondary">
              The brief is written from this deal&apos;s calls and contacts. Each claim carries a source chip; select one to jump to the quote. Nothing here comes from a model: the writer is rules, and the streaming and checking are the parts that would carry over.
            </Typography>
          )}
          <Stack spacing={1.25}>
            {lines.map((l, i) => {
              const k = KIND[l.kind] ?? KIND.header;
              const last = i === lines.length - 1 && status === "streaming";
              return (
                <Stack key={i} direction="row" spacing={1.25} alignItems="flex-start" data-line={l.kind}>
                  <Chip size="small" variant="outlined" color={k.color} label={k.label} sx={{ flex: "none", minWidth: 96, mt: 0.1 }} />
                  <Typography variant="body2" component="p" className={last ? "caret" : undefined} sx={{ m: 0, lineHeight: 1.55 }}>
                    {l.text}
                    {!last &&
                      l.cites.map((c) => {
                        const s = by.get(c);
                        return (
                          <Chip
                            key={c}
                            size="small"
                            clickable
                            onClick={() => onCite(c)}
                            label={s ? `${s.speaker.split(" ")[0]}, ${shortDate(s.day)}` : c}
                            aria-label={s ? `Source: ${s.speaker} in the ${s.call.toLowerCase()} on ${shortDate(s.day)}` : `Source ${c}`}
                            sx={{ ml: 0.75, height: 22, verticalAlign: "baseline" }}
                            data-cite={c}
                          />
                        );
                      })}
                  </Typography>
                </Stack>
              );
            })}
          </Stack>
        </Box>
        {status === "error" && (
          <Alert severity="error" sx={{ mt: 1.5 }} action={<Button color="inherit" size="small" onClick={() => dispatch(runBrief(dealId, demoGuard))}>Try again</Button>}>
            {b.error}
          </Alert>
        )}
        {status === "done" && (
          <Stack spacing={1} sx={{ mt: 1.5 }}>
            <Typography variant="caption" color="text.secondary" data-testid="brief-done">
              Brief ready. {lines.reduce((n, l) => n + l.cites.length, 0)} source links checked against this deal&apos;s calls.
            </Typography>
            {b.removed.length > 0 && (
              <Alert icon={<GppMaybeIcon />} severity="warning" data-testid="guardrail-alert">
                <strong>{b.removed.length} claims were removed before they reached you.</strong>
                <ul style={{ margin: "4px 0 0", paddingLeft: 18 }}>
                  {b.removed.map((r) => (
                    <li key={r.text}>
                      “{r.text}” — {r.reason}.
                    </li>
                  ))}
                </ul>
              </Alert>
            )}
          </Stack>
        )}
      </CardContent>
    </Card>
  );
}
