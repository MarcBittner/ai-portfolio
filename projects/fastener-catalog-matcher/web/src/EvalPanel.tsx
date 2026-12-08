import { Alert, Card, CardContent, Chip, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import { useAtom } from "jotai";
import { useEffect } from "react";
import { api } from "./api";
import { evalAtom } from "./state";

const pct = (n: number | null) => (n === null ? "—" : n.toFixed(3));

export default function EvalPanel() {
  const [ev, setEv] = useAtom(evalAtom);
  useEffect(() => { if (!ev) api.eval().then(setEv); }, []);
  if (!ev) return <Typography>Loading…</Typography>;
  const m = ev.metrics;
  return (
    <Stack spacing={2} data-testid="eval">
      <Alert severity={ev.passed ? "success" : "error"}>
        Regression gate {ev.passed ? "passed" : "FAILED"}: {ev.cases} hand-labelled synthetic RFQ lines, code path only (no model), identical on every run.
      </Alert>
      <Card><CardContent>
        <Typography variant="subtitle2" sx={{ mb: 1 }}>Per class</Typography>
        <Table size="small"><TableHead><TableRow><TableCell>Class</TableCell><TableCell align="right">Cases</TableCell><TableCell align="right">Precision</TableCell><TableCell align="right">Recall</TableCell></TableRow></TableHead>
          <TableBody>{ev.per_class.map((c) => (
            <TableRow key={c.class}><TableCell>{c.class}</TableCell><TableCell align="right">{c.cases}</TableCell><TableCell align="right">{pct(c.precision)}</TableCell><TableCell align="right">{pct(c.recall)}</TableCell></TableRow>
          ))}</TableBody></Table>
        <Stack direction="row" spacing={1} sx={{ mt: 2 }} flexWrap="wrap" useFlexGap>
          <Chip label={`class accuracy ${pct(m.class_accuracy)} (gate ≥ ${ev.gate.class_accuracy})`} />
          <Chip label={`exact SKU on matched ${pct(m.sku_accuracy)} (gate ${ev.gate.sku_accuracy})`} />
        </Stack>
      </CardContent></Card>
      <Card><CardContent>
        <Typography variant="subtitle2" sx={{ mb: 1 }}>Number-drift and citation check on model text</Typography>
        <Typography variant="body2">
          {ev.drift.caught} of {ev.drift.bad_probes} wrong narrations caught (altered totals, quantities, invented SKU ids);
          {" "}{ev.drift.false_alarms} false alarms on {ev.drift.clean_probes} correct ones.
        </Typography>
      </CardContent></Card>
      <Card><CardContent>
        <Typography variant="subtitle2" sx={{ mb: 1 }}>Known limits, reported on purpose</Typography>
        <Typography variant="body2">
          {ev.limits.cases} phrasings the parser does not understand yet (bare “8mm”, inch size without a TPI, “flat washer” without a grade):
          {" "}{ev.limits.sent_to_review} were sent to human review, {ev.limits.wrong_sku} produced a wrong SKU. Gate: never a wrong SKU.
        </Typography>
      </CardContent></Card>
    </Stack>
  );
}
