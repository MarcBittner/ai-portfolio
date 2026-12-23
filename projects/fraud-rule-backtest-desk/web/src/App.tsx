import {
  Alert, AppBar, Box, Button, Checkbox, Chip, Container, FormControlLabel, MenuItem, Paper, Stack, Table, TableBody,
  TableCell, TableContainer, TableHead, TableRow, TextField, Toolbar, Typography,
} from "@mui/material";
import { useEffect, useState } from "react";
import { Case, Published, Result, Rule, Scenario, Summary, call, money } from "./api";
import { CasePanel } from "./CasePanel";

type NumberField = "min_amount" | "max_amount" | "window_hours" | "min_count" | "min_total" | "cashout_percent" | "cashout_hours";
const FIELDS: [NumberField, string][] = [
  ["min_amount", "Smallest amount"], ["max_amount", "Largest amount"], ["window_hours", "Window (hours)"],
  ["min_count", "At least this many"], ["min_total", "Window total at least"],
  ["cashout_percent", "Then % sent out"], ["cashout_hours", "Sent out within (hours)"],
];
const KINDS = [["deposit", "Cash deposit"], ["transfer_in", "Incoming transfer"], ["transfer_out", "Outgoing transfer"], ["card", "Card charge"]];

function Compare({ live, draft }: { live: Summary; draft: Summary }) {
  const rows: [string, (s: Summary) => string][] = [
    ["Scheme accounts caught", (s) => `${s.caught} of ${s.targets}`],
    ["Honest accounts alerted", (s) => String(s.false_positives)],
    ["Alerts that are fraud", (s) => (s.alerts ? `${Math.round(s.precision * 100)}%` : "no alerts")],
    ["Alerts per week", (s) => String(s.per_week)],
  ];
  return (
    <TableContainer>
      <Table size="small">
        <TableHead>
          <TableRow><TableCell>Over 60 days of history</TableCell><TableCell>Live rule</TableCell><TableCell>Your rule</TableCell></TableRow>
        </TableHead>
        <TableBody>
          {rows.map(([label, f]) => (
            <TableRow key={label}>
              <TableCell>{label}</TableCell><TableCell>{f(live)}</TableCell><TableCell sx={{ fontWeight: 700 }}>{f(draft)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

export function App() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [id, setId] = useState("structuring");
  const [rule, setRule] = useState<Rule | null>(null);
  const [ran, setRan] = useState<Rule | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [published, setPublished] = useState<Published[]>([]);
  const [item, setItem] = useState<Case | null>(null);
  const [error, setError] = useState("");
  const scenario = scenarios.find((s) => s.id === id);
  const fail = (e: Error) => setError(e.message);

  const run = (scenarioId: string, r: Rule) =>
    call<Result>("/api/backtest", { scenario: scenarioId, rule: r })
      .then((res) => { setResult(res); setRan(r); setError(""); })
      .catch(fail);

  const pick = (s: Scenario) => {
    setId(s.id); setRule(s.draft); setResult(null); setItem(null);
    run(s.id, s.draft);
  };

  const load = () => {
    call<Scenario[]>("/api/scenarios").then((s) => { setScenarios(s); pick(s[0]); }).catch(fail);
    call<Published[]>("/api/rules").then(setPublished).catch(fail);
  };
  useEffect(load, []);

  const publish = () =>
    call<Published[]>("/api/rules", { scenario: id, rule: ran }).then((p) => { setPublished(p); setError(""); }).catch(fail);
  const investigate = (account_id: string) =>
    call<Case>("/api/cases", { account_id, rule_name: ran!.name })
      .then((c) => { setItem(c); setTimeout(() => document.getElementById("case")?.scrollIntoView({ behavior: "smooth" }), 50); })
      .catch(fail);
  const reset = () => call("/api/reset", {}).then(load).catch(fail);
  const stale = rule && ran && JSON.stringify(rule) !== JSON.stringify(ran);

  return (
    <>
      <AppBar position="static">
        <Toolbar sx={{ flexWrap: "wrap", gap: 1, py: 1 }}>
          <Typography variant="h6" component="h1" sx={{ flexGrow: 1 }}>Fraud rule backtest desk</Typography>
          <Button color="inherit" variant="outlined" onClick={reset}>Reset</Button>
        </Toolbar>
      </AppBar>
      <Container maxWidth="lg" sx={{ py: 2 }}>
        <Stack spacing={2}>
          <Typography>
            A new fraud scheme is slipping past transaction monitoring. Write a rule, test it on past activity, then work
            the alerts into cases and a filing draft. All data is invented.
          </Typography>
          {error && <Alert severity="warning">{error}</Alert>}
          {scenario && rule && (
            <>
              <Paper sx={{ p: 2 }}>
                <Typography variant="h6">1. Scheme</Typography>
                <Stack direction="row" flexWrap="wrap" useFlexGap spacing={1} sx={{ my: 1 }}>
                  {scenarios.map((s) => (
                    <Chip key={s.id} label={s.title} color={s.id === id ? "primary" : "default"} onClick={() => pick(s)} />
                  ))}
                </Stack>
                <Typography>{scenario.story}</Typography>
                <Alert severity={scenario.live_result.caught < scenario.live_result.targets ? "error" : "warning"} sx={{ mt: 1 }}>
                  Live rule "{scenario.live.name}" catches {scenario.live_result.caught} of {scenario.live_result.targets} scheme
                  accounts and alerts {scenario.live_result.false_positives} honest ones.
                </Alert>
              </Paper>
              <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "minmax(0, 1fr)", md: "minmax(0, 1fr) minmax(0, 1fr)" } }}>
                <Paper sx={{ p: 2 }}>
                  <Typography variant="h6" gutterBottom>2. Your rule</Typography>
                  <Box sx={{ display: "grid", gap: 1.5, gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))" }}>
                    <TextField size="small" label="Rule name" value={rule.name} sx={{ gridColumn: "1 / -1" }}
                      onChange={(e) => setRule({ ...rule, name: e.target.value })} />
                    <TextField size="small" select label="Transaction type" value={rule.kind}
                      onChange={(e) => setRule({ ...rule, kind: e.target.value as Rule["kind"] })}>
                      {KINDS.map(([v, l]) => <MenuItem key={v} value={v}>{l}</MenuItem>)}
                    </TextField>
                    {FIELDS.map(([key, label]) => (
                      <TextField key={key} size="small" type="number" label={label} value={rule[key]}
                        onChange={(e) => setRule({ ...rule, [key]: Number(e.target.value) })} />
                    ))}
                  </Box>
                  <FormControlLabel label="Only from a first-seen device" control={
                    <Checkbox checked={rule.new_device_only} onChange={(e) => setRule({ ...rule, new_device_only: e.target.checked })} />
                  } />
                  <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
                    <Button variant="contained" onClick={() => run(id, rule)}>Run backtest</Button>
                    <Button variant="outlined" onClick={publish} disabled={!result || !!stale}>Publish to shadow</Button>
                  </Stack>
                  {stale && <Typography variant="body2" color="warning.main" sx={{ mt: 1 }}>Rule changed. Run the backtest again.</Typography>}
                </Paper>
                <Paper sx={{ p: 2 }}>
                  <Typography variant="h6" gutterBottom>Backtest</Typography>
                  {result && <Compare live={scenario.live_result} draft={result.summary} />}
                  {result && result.summary.missed.length > 0 && (
                    <Typography variant="body2" sx={{ mt: 1 }}>Still missed: {result.summary.missed.join(", ")}</Typography>
                  )}
                  {published.length > 0 && (
                    <Box sx={{ mt: 2 }}>
                      <Typography variant="subtitle2">Running in shadow (alerts recorded, nobody paged)</Typography>
                      {published.map((p) => (
                        <Typography key={p.version} variant="body2">
                          v{p.version} {p.rule.name}: {p.summary.caught} of {p.summary.targets} caught, {p.summary.false_positives} honest
                        </Typography>
                      ))}
                    </Box>
                  )}
                  {result && (
                    <Box component="details" sx={{ mt: 2 }}>
                      <summary>Query that ran</summary>
                      <Box component="pre" sx={{ overflowX: "auto", bgcolor: "grey.100", p: 1, fontSize: 12 }}>
                        {result.sql}{"\n\n"}{JSON.stringify(result.params)}
                      </Box>
                    </Box>
                  )}
                </Paper>
              </Box>
              {result && (
                <Paper sx={{ p: 2 }}>
                  <Typography variant="h6">3. Alerts from your rule ({result.alerts.length})</Typography>
                  <TableContainer sx={{ maxHeight: 360 }}>
                    <Table size="small" stickyHeader>
                      <TableHead>
                        <TableRow>{["Account", "First alert", "Transactions", "Total", "Planted label", ""].map((h) => <TableCell key={h}>{h}</TableCell>)}</TableRow>
                      </TableHead>
                      <TableBody>
                        {result.alerts.map((a) => (
                          <TableRow key={a.account_id} selected={item?.account_id === a.account_id}>
                            <TableCell sx={{ whiteSpace: "nowrap" }}>{a.account_id}</TableCell>
                            <TableCell sx={{ whiteSpace: "nowrap" }}>{a.when}</TableCell>
                            <TableCell>{a.count}</TableCell><TableCell align="right">{money(a.total)}</TableCell>
                            <TableCell>{a.label ?? "honest"}</TableCell>
                            <TableCell><Button size="small" onClick={() => investigate(a.account_id)}>Investigate</Button></TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                </Paper>
              )}
              {item && <CasePanel key={item.account_id} item={item} onChange={setItem} />}
            </>
          )}
        </Stack>
      </Container>
    </>
  );
}
