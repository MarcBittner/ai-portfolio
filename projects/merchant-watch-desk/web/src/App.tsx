import {
  Alert as Notice, Box, Button, Card, CardActionArea, CardContent, Chip, Container, Stack, Tab, Tabs, TextField, Typography,
} from "@mui/material";
import { useCallback, useEffect, useState } from "react";
import { Alert, Detail, Monitor, Replay, State, Summary, call, shown } from "./api";

const TOUR = [
  { tab: 0, title: "Open an alert", text: "Tap a card in the queue. The chart shows the figure against its limit. Choose Real problem or False alarm." },
  { tab: 0, title: "Find the false alarm", text: "Glowhaus Beauty jumped in orders because of a sale. Open it and press False alarm." },
  { tab: 1, title: "Try a tighter limit", text: "Under Missed first instalments, set the limit to 9 and press Replay. Compare the days to alert, then try 8." },
  { tab: 1, title: "Publish it", text: "Set 9 again, replay, and press Publish. The queue is rebuilt from your rule." },
];
const STATUS: Record<string, string> = { open: "Open", watching: "Watching", real: "Real problem", false_alarm: "False alarm" };

export default function App() {
  const [state, setState] = useState<State>();
  const [tab, setTab] = useState(0);
  const [step, setStep] = useState(0);
  const [error, setError] = useState("");

  const load = useCallback(() => call<State>("/api/state").then(setState).catch((e) => setError(e.message)), []);
  useEffect(() => void load(), [load]);

  const run = async (path: string, body: unknown) => {
    try {
      await call(path, body);
      setError("");
      await load();
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    }
  };

  return (
    <Container maxWidth="md" sx={{ py: 2 }}>
      <Typography variant="h5" component="h1" fontWeight={700}>Merchant Watch Desk</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Monitors over merchants who sell on instalments: what fired, whether it was right, and what a new limit would change.
        {state?.source === "yours" ? " Showing the figures you pasted." : " All merchants and figures are invented."}
      </Typography>

      {step < TOUR.length ? (
        <Notice severity="info" icon={false} sx={{ mb: 2 }}>
          <Typography fontWeight={700}>Tour {step + 1} of {TOUR.length}: {TOUR[step].title}</Typography>
          <Typography variant="body2">{TOUR[step].text}</Typography>
          <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
            {step > 0 && <Button size="small" onClick={() => { setStep(step - 1); setTab(TOUR[step - 1].tab); }}>Back</Button>}
            <Button size="small" variant="contained" onClick={() => { setStep(step + 1); setTab(TOUR[step + 1]?.tab ?? tab); }}>
              {step + 1 < TOUR.length ? "Next step" : "Finish"}
            </Button>
            <Button size="small" onClick={() => setStep(TOUR.length)}>Close tour</Button>
          </Stack>
        </Notice>
      ) : (
        <Button size="small" onClick={() => { setStep(0); setTab(0); }}>Show the tour</Button>
      )}

      <Tabs value={tab} onChange={(_, v) => setTab(v)} variant="fullWidth" sx={{ mb: 2 }}>
        <Tab label="Queue" />
        <Tab label="Monitors" />
        <Tab label="Your data" />
      </Tabs>
      {error && <Notice severity="error" sx={{ mb: 2 }} onClose={() => setError("")}>{error}</Notice>}
      {!state && !error && <Typography>Loading</Typography>}
      {state && tab === 0 && <Queue state={state} run={run} />}
      {state && tab === 1 && <Monitors state={state} run={run} />}
      {state && tab === 2 && <Data source={state.source} run={run} />}
    </Container>
  );
}

type Run = (path: string, body: unknown) => Promise<boolean>;

function Queue({ state, run }: { state: State; run: Run }) {
  const [open, setOpen] = useState("");
  const waiting = state.alerts.filter((a) => a.status === "open");
  const oldest = waiting.reduce((n, a) => Math.max(n, a.age), 0);
  return (
    <Stack spacing={1}>
      <Typography variant="body2">
        {waiting.length} of {state.alerts.length} alerts not yet looked at
        {waiting.length > 0 && `, the oldest fired ${oldest} days ago`}. {state.merchants} merchants, {state.days} days.
      </Typography>
      {state.alerts.length === 0 && <Typography>No monitor fired on these figures.</Typography>}
      {state.alerts.map((a) => (
        <Card key={a.id} variant="outlined">
          <CardActionArea onClick={() => setOpen(open === a.id ? "" : a.id)} aria-expanded={open === a.id}>
            <CardContent sx={{ py: 1.5 }}>
              <Stack direction="row" justifyContent="space-between" spacing={1}>
                <Typography fontWeight={700}>{a.name}</Typography>
                <Chip size="small" label={STATUS[a.status]}
                  color={a.status === "real" ? "error" : a.status === "open" ? "warning" : "default"} />
              </Stack>
              <Typography variant="body2" color="text.secondary">
                {a.label}: {shown(a.monitor, a.value)}, limit {shown(a.monitor, a.threshold)}. Fired {a.date}.
              </Typography>
            </CardContent>
          </CardActionArea>
          {open === a.id && <Case alert={a} run={run} />}
        </Card>
      ))}
    </Stack>
  );
}

function Case({ alert, run }: { alert: Alert; run: Run }) {
  const [detail, setDetail] = useState<Detail>();
  const [note, setNote] = useState(alert.note);
  const [truth, setTruth] = useState(false);
  useEffect(() => {
    call<Detail>(`/api/merchants/${alert.merchant}?monitor=${alert.monitor}`).then(setDetail).catch(() => undefined);
  }, [alert.merchant, alert.monitor]);
  return (
    <CardContent sx={{ pt: 0 }}>
      {detail && <Chart detail={detail} monitor={alert.monitor} />}
      <Typography variant="body2" sx={{ mb: 1 }}>{alert.orders} orders in the window the alert used.</Typography>
      <TextField fullWidth size="small" label="Note for the team" value={note} inputProps={{ maxLength: 240 }}
        onChange={(e) => setNote(e.target.value)} />
      <Stack direction="row" flexWrap="wrap" gap={1} sx={{ mt: 1 }}>
        {["real", "false_alarm", "watching", "open"].map((s) => (
          <Button key={s} size="small" variant={alert.status === s ? "contained" : "outlined"}
            onClick={() => run(`/api/alerts/${alert.id}`, { status: s, note })}>{STATUS[s]}</Button>
        ))}
      </Stack>
      {detail?.note && (truth
        ? <Typography variant="body2" sx={{ mt: 1 }}>{detail.note}</Typography>
        : <Button size="small" sx={{ mt: 1 }} onClick={() => setTruth(true)}>What really happened</Button>)}
    </CardContent>
  );
}

function Chart({ detail, monitor }: { detail: Detail; monitor: string }) {
  const top = Math.max(detail.threshold, ...detail.values.map((v) => v ?? 0)) * 1.15;
  const x = (i: number) => (i / Math.max(1, detail.values.length - 1)) * 300;
  const y = (v: number) => 90 - (v / top) * 90;
  const points = detail.values.flatMap((v, i) => (v === null ? [] : [`${x(i)},${y(v)}`])).join(" ");
  return (
    <Box sx={{ mb: 1 }}>
      <svg viewBox="0 0 300 90" width="100%" role="img" aria-label="The figure day by day against its limit">
        <line x1="0" x2="300" y1={y(detail.threshold)} y2={y(detail.threshold)} stroke="#c62828" strokeDasharray="5 4" />
        <polyline points={points} fill="none" stroke="#1f4e5f" strokeWidth="2" />
      </svg>
      <Typography variant="caption">
        {detail.values.length} days. Dashed line: the limit, {shown(monitor, detail.threshold)}.
      </Typography>
    </Box>
  );
}

function Monitors({ state, run }: { state: State; run: Run }) {
  return (
    <Stack spacing={2}>
      {state.monitors.map((m) => <Editor key={`${m.key}-${m.threshold}-${m.window}-${m.min_orders}`} monitor={m} state={state} run={run} />)}
    </Stack>
  );
}

const describe = (s: Summary) =>
  s.caught === undefined
    ? `${s.alerts} alerts`
    : `${s.alerts} alerts, ${s.caught} of ${s.planted} planted problems caught, ${s.median_days ?? "no"} days to alert (median), ${s.false_alerts} false`;

function Editor({ monitor, state, run }: { monitor: Monitor; state: State; run: Run }) {
  const jump = monitor.key === "volume_jump";
  const scale = jump ? 1 : 100;
  const [limit, setLimit] = useState(String(+(monitor.threshold * scale).toFixed(2)));
  const [days, setDays] = useState(String(monitor.window));
  const [min, setMin] = useState(String(monitor.min_orders));
  const [result, setResult] = useState<Replay>();
  const [error, setError] = useState("");
  const draft = { key: monitor.key, window: Number(days), threshold: Number(limit) / scale, min_orders: Number(min) };
  const health = state.health.find((h) => h.key === monitor.key)!;
  const edit = (set: (v: string) => void) => (e: { target: { value: string } }) => { set(e.target.value); setResult(undefined); };
  const replay = () => call<Replay>("/api/replay", draft)
    .then((r) => { setResult(r); setError(""); })
    .catch((e) => { setResult(undefined); setError(e.message); });
  return (
    <Card variant="outlined" component="section" aria-label={monitor.label}>
      <CardContent>
        <Typography fontWeight={700}>{monitor.label}{monitor.changed && " (your rule)"}</Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
          Alerts: {health.alerts}. Reviewed: {health.reviewed}. Marked false: {health.false_alarms}.
        </Typography>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1}>
          <TextField size="small" type="number" label={jump ? "Limit (times usual)" : "Limit (%)"} value={limit} onChange={edit(setLimit)} />
          <TextField size="small" type="number" label="Days in window (3 to 28)" value={days} onChange={edit(setDays)} />
          <TextField size="small" type="number" label="Fewest orders" value={min} onChange={edit(setMin)} />
        </Stack>
        <Stack direction="row" spacing={1} sx={{ mt: 1.5 }}>
          <Button variant="contained" onClick={replay}>Replay</Button>
          <Button variant="outlined" disabled={!result} onClick={() => run("/api/monitors", draft)}>Publish</Button>
        </Stack>
        {error && <Notice severity="error" sx={{ mt: 1 }}>{error}</Notice>}
        {result && (
          <Box sx={{ mt: 1.5 }}>
            <Typography variant="body2">Now: {describe(result.live)}.</Typography>
            <Typography variant="body2" fontWeight={700}>Your rule: {describe(result.draft)}.</Typography>
            {result.newly_alerted.length > 0 && <Typography variant="body2">Newly alerted: {result.newly_alerted.join(", ")}.</Typography>}
            {result.no_longer.length > 0 && <Typography variant="body2">No longer alerted: {result.no_longer.join(", ")}.</Typography>}
          </Box>
        )}
      </CardContent>
    </Card>
  );
}

const EXAMPLE = ["merchant,date,orders,first_due,first_late,refunds,disputes",
  ...Array.from({ length: 30 }, (_, i) => `Corner Shop,2026-03-${String(i + 1).padStart(2, "0")},20,20,${i < 14 ? 1 : 5},1,0`)].join("\n");

function Data({ source, run }: { source: string; run: Run }) {
  const [text, setText] = useState("");
  const [done, setDone] = useState("");
  return (
    <Stack spacing={1.5}>
      <Typography variant="body2">
        Paste one row for each merchant and day, and the same monitors run on it. Use made-up or anonymous figures: this is a public demo.
      </Typography>
      <TextField multiline minRows={6} maxRows={14} label="CSV" value={text} onChange={(e) => setText(e.target.value)}
        inputProps={{ style: { fontFamily: "monospace", fontSize: 12 } }} />
      <Stack direction="row" flexWrap="wrap" gap={1}>
        <Button variant="outlined" onClick={() => setText(EXAMPLE)}>Fill in an example</Button>
        <Button variant="contained" onClick={async () => setDone((await run("/api/data", { csv: text })) ? "Loaded. Open the queue." : "")}>
          Run the monitors
        </Button>
        <Button onClick={async () => setDone((await run("/api/reset", {})) ? "Back to the sample, with the starting rules." : "")}>
          Reset
        </Button>
      </Stack>
      {done && <Notice severity="success">{done}</Notice>}
      {source === "yours" && <Typography variant="body2">Your figures are in use. Reset removes them.</Typography>}
    </Stack>
  );
}
