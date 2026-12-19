import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import LockIcon from "@mui/icons-material/Lock";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import CircularProgress from "@mui/material/CircularProgress";
import Skeleton from "@mui/material/Skeleton";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import Grid from "@mui/material/Grid2";
import { useCallback, useEffect, useState } from "react";
import { Link as RouterLink, useParams } from "react-router-dom";
import Brief from "../components/Brief";
import HealthPill from "../components/HealthPill";
import { useCacheHit } from "../components/hooks";
import SyncChip from "../components/SyncChip";
import { money, shortDate } from "../format";
import { useAppDispatch } from "../store";
import { useChangeStageMutation, useDealQuery } from "../store/api";
import { walk } from "../store/slices";

const STAGES = ["Discovery", "Evaluation", "Proposal", "Negotiation", "Closed won"];

export default function DealDetail() {
  const { id = "" } = useParams();
  const q = useDealQuery(id);
  useCacheHit(q);
  const dispatch = useAppDispatch();
  const [change, { isLoading: moving }] = useChangeStageMutation();
  const [focus, setFocus] = useState<string | null>(null);
  const d = q.data;

  useEffect(() => {
    if (d && d.id === "D-104") dispatch(walk.actions.complete("deal"));
  }, [d, dispatch]);

  const cite = useCallback((sid: string) => {
    setFocus(sid);
    const el = document.getElementById(`snip-${sid}`);
    el?.scrollIntoView({ behavior: "smooth", block: "center" });
    el?.focus({ preventScroll: true });
  }, []);

  if (q.isError) {
    return (
      <Stack spacing={2}>
        <Button component={RouterLink} to="/deals" startIcon={<ArrowBackIcon />} sx={{ alignSelf: "flex-start" }}>
          All deals
        </Button>
        <Alert severity="error">{(q.error as { message?: string })?.message ?? "Could not load this deal."}</Alert>
      </Stack>
    );
  }
  if (!d) {
    return (
      <Stack spacing={2} aria-busy="true">
        <Skeleton height={48} width={320} />
        <Skeleton variant="rounded" height={160} />
        <Skeleton variant="rounded" height={260} />
      </Stack>
    );
  }
  const i = STAGES.indexOf(d.stage);
  const next = STAGES[i + 1];
  const prev = STAGES[i - 1];
  const total = d.base + d.signals.reduce((n, s) => n + s.points, 0);

  return (
    <Stack spacing={2.5}>
      <Stack direction="row" alignItems="center" spacing={1} flexWrap="wrap" useFlexGap>
        <Button component={RouterLink} to="/deals" startIcon={<ArrowBackIcon />} size="small">
          All deals
        </Button>
        <Box sx={{ flex: 1 }} />
        <SyncChip url={`/api/deals/${id}`} fetching={q.isFetching} />
      </Stack>

      <Stack direction={{ xs: "column", md: "row" }} spacing={2} alignItems={{ md: "center" }}>
        <Box sx={{ flex: 1 }}>
          <Typography variant="h4" component="h1">
            {d.account}
          </Typography>
          <Typography color="text.secondary">
            {d.industry} · {money(d.amount_k)} · closes {shortDate(d.close_date)} · {d.next_step ? `Next: ${d.next_step}` : "No next step"}
          </Typography>
        </Box>
        <Stack direction="row" spacing={1.5} alignItems="center">
          <Box sx={{ position: "relative", display: "inline-flex" }} aria-hidden>
            <CircularProgress variant="determinate" value={100} size={64} thickness={4} sx={{ color: "divider", position: "absolute" }} />
            <CircularProgress variant="determinate" value={d.score} size={64} thickness={4} color={d.label === "Healthy" ? "success" : d.label === "Watch" ? "warning" : "error"} />
            <Typography sx={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", fontWeight: 800 }}>{d.score}</Typography>
          </Box>
          <HealthPill score={d.score} label={d.label} />
        </Stack>
      </Stack>

      <Card component="section" aria-labelledby="stage-h">
        <CardContent>
          <Typography id="stage-h" variant="subtitle2" component="h2" sx={{ mb: 1 }}>
            Stage
          </Typography>
          <Stack direction="row" spacing={0.75} flexWrap="wrap" useFlexGap sx={{ mb: 1.5 }} data-testid="stages">
            {STAGES.map((s, k) => (
              <Chip key={s} label={s} color={s === d.stage ? "primary" : "default"} variant={s === d.stage ? "filled" : "outlined"} size="small" aria-current={s === d.stage ? "step" : undefined} sx={{ opacity: k > i + 1 ? 0.55 : 1 }} />
            ))}
          </Stack>
          <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap" useFlexGap>
            {next && (
              <Button variant="contained" size="small" disabled={moving} onClick={() => change({ id: d.id, stage: next })} data-testid="stage-forward">
                Move to {next}
              </Button>
            )}
            {prev && (
              <Button variant="outlined" size="small" disabled={moving} onClick={() => change({ id: d.id, stage: prev })} data-testid="stage-back">
                Back to {prev}
              </Button>
            )}
            {d.locked && (
              <Chip icon={<LockIcon />} size="small" color="warning" variant="outlined" label={d.locked_reason ?? "Locked"} sx={{ height: "auto", "& .MuiChip-label": { whiteSpace: "normal", py: 0.5 } }} />
            )}
          </Stack>
          <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 1 }}>
            The screen updates the moment you press, then the server decides. If it says no, the change is undone and you are told why.
          </Typography>
        </CardContent>
      </Card>

      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, md: 7 }}>
          <Brief dealId={d.id} snippets={d.snippets} onCite={cite} />
        </Grid>
        <Grid size={{ xs: 12, md: 5 }}>
          <Card component="section" aria-labelledby="why-h" sx={{ height: "100%" }}>
            <CardContent>
              <Typography id="why-h" variant="h6" component="h2" sx={{ mb: 0.5 }}>
                Why {d.score}
              </Typography>
              <Typography variant="caption" color="text.secondary" component="p" sx={{ mb: 1.5 }}>
                Starts at {d.base}. Each signal is a rule with a source; the points add up to the score.
              </Typography>
              <Stack spacing={1.25} component="ul" sx={{ m: 0, p: 0, listStyle: "none" }} data-testid="signals">
                {d.signals.map((s) => (
                  <Stack component="li" key={s.kind} direction="row" spacing={1.25} alignItems="flex-start">
                    <Typography sx={{ minWidth: 38, fontWeight: 800, color: s.points < 0 ? "error.main" : "success.main", fontVariantNumeric: "tabular-nums" }}>
                      {s.points > 0 ? `+${s.points}` : s.points}
                    </Typography>
                    <Box>
                      <Typography variant="body2" sx={{ fontWeight: 650 }}>
                        {s.label}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {s.detail}
                      </Typography>
                      {s.cites.map((c) => (
                        <Chip key={c} size="small" label="source" clickable onClick={() => cite(c)} sx={{ ml: 0.5, height: 20 }} aria-label={`Show the source quote for ${s.label}`} />
                      ))}
                    </Box>
                  </Stack>
                ))}
              </Stack>
              <Typography variant="body2" sx={{ mt: 1.5, fontWeight: 700 }}>
                {d.base} {d.signals.map((s) => (s.points < 0 ? `− ${-s.points}` : `+ ${s.points}`)).join(" ")} = {Math.max(5, Math.min(97, total))}
              </Typography>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      <Card component="section" aria-labelledby="calls-h">
        <CardContent>
          <Typography id="calls-h" variant="h6" component="h2" sx={{ mb: 1.5 }}>
            What was said
          </Typography>
          <Stack spacing={1.25} component="ul" sx={{ m: 0, p: 0, listStyle: "none" }}>
            {d.snippets.map((s) => (
              <Box
                component="li"
                key={s.id}
                id={`snip-${s.id}`}
                tabIndex={-1}
                data-snippet={s.id}
                data-focused={focus === s.id ? "true" : "false"}
                sx={{ p: 1.25, borderRadius: 2, border: 2, borderColor: focus === s.id ? "primary.main" : "transparent", bgcolor: focus === s.id ? "action.selected" : "action.hover", transition: "background-color .2s" }}
              >
                <Typography variant="caption" color="text.secondary">
                  {s.call} · {shortDate(s.day)} · {s.speaker} ({s.side})
                </Typography>
                <Typography variant="body2">“{s.text}”</Typography>
              </Box>
            ))}
          </Stack>
          <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 1.5 }}>
            Contacts: {d.contacts.map((c) => `${c.name} (${c.role}${c.engaged ? "" : ", not engaged"}, last touch ${c.last_touch_days} d)`).join(" · ")}
          </Typography>
        </CardContent>
      </Card>
    </Stack>
  );
}
