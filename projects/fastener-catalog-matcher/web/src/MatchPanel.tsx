import {
  Alert, Box, Button, Card, CardContent, Chip, CircularProgress, Dialog, DialogActions, DialogContent,
  DialogTitle, FormControlLabel, Stack, Switch, Table, TableBody, TableCell, TableHead, TableRow, TextField,
  ToggleButton, ToggleButtonGroup, Typography,
} from "@mui/material";
import { useAtom, useAtomValue, useSetAtom } from "jotai";
import { useState } from "react";
import { api } from "./api";
import {
  analysisAtom, busyAtom, configAtom, errorAtom, providerAtom, selectedIdAtom, selectedRowAtom, sidAtom,
  simulateBadAtom, textAtom,
} from "./state";
import type { Cls, Row } from "./types";

const COLOR: Record<Cls, "success" | "warning" | "error" | "info"> = {
  matched: "success", ambiguous: "warning", no_match: "error", refuse: "info",
};
const money = (n: number | null) => (n === null ? "" : `$${n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);

export default function MatchPanel() {
  const config = useAtomValue(configAtom);
  const sid = useAtomValue(sidAtom);
  const [text, setText] = useAtom(textAtom);
  const [provider, setProvider] = useAtom(providerAtom);
  const [bad, setBad] = useAtom(simulateBadAtom);
  const [analysis, setAnalysis] = useAtom(analysisAtom);
  const [busy, setBusy] = useAtom(busyAtom);
  const [error, setError] = useAtom(errorAtom);
  const setSel = useSetAtom(selectedIdAtom);

  const run = async (t = text, p = provider, b = bad) => {
    setBusy(true); setError(null);
    try {
      const a = await api.analyze(sid, t, p, b);
      setAnalysis(a);
      setSel(a.rows.find((r) => r.class !== "matched")?.id ?? null);
    } catch (e) { setError(String((e as Error).message)); } finally { setBusy(false); }
  };

  return (
    <Stack spacing={2}>
      {error && <Alert severity="error" data-testid="error">{error}</Alert>}
      <Card><CardContent>
        <Stack direction={{ xs: "column", md: "row" }} spacing={2}>
          <Stack spacing={1} sx={{ flex: 1 }}>
            <Typography variant="subtitle2">1. Pick a sample RFQ (or paste your own lines)</Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
              {config && Object.entries(config.scenarios).map(([k, s]) => (
                <Button key={k} size="small" variant="outlined" data-testid={`scenario-${k}`}
                  onClick={() => { setText(s.text); run(s.text); }}>{s.title}</Button>
              ))}
            </Stack>
            <TextField multiline minRows={6} value={text} onChange={(e) => setText(e.target.value)} fullWidth
              inputProps={{ "data-testid": "rfq-text", style: { fontFamily: "ui-monospace, monospace", fontSize: 13 } }} />
          </Stack>
          <Stack spacing={1.5} sx={{ width: { md: 300 } }}>
            <Typography variant="subtitle2">2. Choose who resolves the ambiguous lines</Typography>
            <ToggleButtonGroup exclusive size="small" value={provider} onChange={(_, v) => v && setProvider(v)}>
              <ToggleButton value="offline" data-testid="provider-offline">Code only</ToggleButton>
              <ToggleButton value="llm" disabled={!config?.llm_available} data-testid="provider-llm">+ free LLM</ToggleButton>
            </ToggleButtonGroup>
            <FormControlLabel control={<Switch checked={bad} onChange={(e) => setBad(e.target.checked)} data-testid="simulate-bad" />}
              label="Simulate a wrong model answer" />
            <Button variant="contained" onClick={() => run()} disabled={busy || !text.trim()} data-testid="analyze">
              {busy ? <CircularProgress size={18} color="inherit" /> : "Analyze"}
            </Button>
            {busy && provider === "llm" && <Typography variant="caption">The small CPU model answers in a few seconds per line.</Typography>}
          </Stack>
        </Stack>
      </CardContent></Card>
      {analysis && <Results />}
    </Stack>
  );
}

function Results() {
  const a = useAtomValue(analysisAtom)!;
  const [sel, setSel] = useAtom(selectedIdAtom);
  return (
    <Stack direction={{ xs: "column", lg: "row" }} spacing={2} alignItems="flex-start">
      <Card sx={{ flex: 3, width: "100%" }}><CardContent>
        <Stack direction="row" spacing={1} sx={{ mb: 1 }} alignItems="center">
          <Typography variant="subtitle2" sx={{ flex: 1 }}>3. Result. Click a row for the evidence.</Typography>
          {(Object.keys(a.counts) as Cls[]).map((c) => (
            <Chip key={c} size="small" color={COLOR[c]} label={`${c.replace("_", " ")} ${a.counts[c]}`} />
          ))}
        </Stack>
        <Table size="small" data-testid="result-table">
          <TableHead><TableRow>
            <TableCell>Line</TableCell><TableCell>Outcome</TableCell><TableCell>SKU</TableCell>
            <TableCell align="right">Conf.</TableCell><TableCell align="right">Qty</TableCell><TableCell align="right">Line total</TableCell>
          </TableRow></TableHead>
          <TableBody>
            {a.rows.map((r) => (
              <TableRow key={r.id} hover selected={r.id === sel} onClick={() => setSel(r.id)} sx={{ cursor: "pointer" }} data-testid={`row-${r.id}`}>
                <TableCell sx={{ fontFamily: "ui-monospace, monospace", maxWidth: 280 }}>{r.text}</TableCell>
                <TableCell>
                  <Chip size="small" color={COLOR[r.class]} label={r.override ? "overridden" : r.class.replace("_", " ")} />
                  {r.review && !r.override && <Chip size="small" variant="outlined" sx={{ ml: 0.5 }} label="human review" />}
                </TableCell>
                <TableCell sx={{ fontSize: 12 }}>{r.effective_sku ?? "—"}</TableCell>
                <TableCell align="right">{r.confidence === null ? "—" : r.confidence.toFixed(2)}</TableCell>
                <TableCell align="right">{r.qty ?? ""}</TableCell>
                <TableCell align="right">{money(r.line_total)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <QuoteBox />
      </CardContent></Card>
      <Detail />
    </Stack>
  );
}

function QuoteBox() {
  const q = useAtomValue(analysisAtom)!.quote;
  const n = q.narration;
  return (
    <Box sx={{ mt: 2, p: 1.5, border: "1px solid #d0d7de", borderRadius: 1, bgcolor: "#fff" }} data-testid="quote">
      <Stack direction="row" spacing={2} alignItems="baseline">
        <Typography variant="h6" data-testid="quote-total">{money(q.total)}</Typography>
        <Typography variant="body2">{q.priced} of {q.lines} lines priced; {q.pending} need a person.</Typography>
      </Stack>
      <Typography variant="body2" sx={{ mt: 1 }} data-testid="narration">{n.text}</Typography>
      <Stack direction="row" spacing={1} sx={{ mt: 1 }} flexWrap="wrap" useFlexGap>
        <Chip size="small" label={n.source === "model" ? "cover note: written by the model, verified" : "cover note: written by code"}
          color={n.source === "model" ? "success" : "default"} />
        {n.tier && <Chip size="small" variant="outlined" label={`model tier: ${n.tier}`} />}
        {n.overridden && <Chip size="small" color="error" label="model note rejected, replaced" data-testid="narration-overridden" />}
      </Stack>
      {n.overridden && n.model_text && (
        <Alert severity="error" sx={{ mt: 1 }} data-testid="drift-detail">
          <b>Model said:</b> {n.model_text}<br />
          {n.verification.drift.map((d, i) => <div key={i}>Stated {d.stated}; code computed {d.code_value} ({d.nearest}).</div>)}
          {n.verification.dropped_ids.length > 0 && <div>Not in the catalog or the quote, dropped: {n.verification.dropped_ids.join(", ")}.</div>}
        </Alert>
      )}
      {n.label && n.tier !== "simulated" && <Typography variant="caption" color="text.secondary">{n.label}</Typography>}
    </Box>
  );
}

function Detail() {
  const row = useAtomValue(selectedRowAtom);
  if (!row) return <Card sx={{ flex: 2, width: "100%" }}><CardContent><Typography variant="body2">Click a row to see why.</Typography></CardContent></Card>;
  return (
    <Card sx={{ flex: 2, width: "100%" }} data-testid="detail"><CardContent>
      <Stack spacing={1.2}>
        <Typography variant="subtitle2">Why {row.id} came out as {row.class.replace("_", " ")}</Typography>
        <Typography variant="body2" data-testid="explain">{row.explain}</Typography>
        {row.class === "refuse" && <Alert severity="info" data-testid="guardrail">Guardrail ({row.guard}): stopped before any model call.</Alert>}
        {row.spec && (
          <Stack direction="row" spacing={0.5} flexWrap="wrap" useFlexGap>
            {Object.entries(row.spec).filter(([, v]) => v !== null).map(([k, v]) => <Chip key={k} size="small" variant="outlined" label={`${k}: ${v}`} />)}
          </Stack>
        )}
        {row.stock_note && <Alert severity="warning">{row.stock_note}</Alert>}
        {row.suggestion && <Suggestion row={row} />}
        {row.class !== "refuse" && <Candidates row={row} />}
      </Stack>
    </CardContent></Card>
  );
}

function Suggestion({ row }: { row: Row }) {
  const s = row.suggestion!;
  const small = s.tier === "fallback" || s.tier === "offline" || s.tier === "simulated";
  return (
    <Box sx={{ p: 1, border: "1px dashed #999", borderRadius: 1 }} data-testid="suggestion">
      <Typography variant="caption" sx={{ fontWeight: 600 }}>Model suggestion (never applied automatically)</Typography>
      {s.status === "suggested" && <Typography variant="body2">{s.sku}<br />{s.reason}</Typography>}
      {s.status === "dropped" && <Alert severity="error" sx={{ mt: 0.5 }} data-testid="suggestion-dropped">Dropped: the model cited {s.dropped_ids?.join(", ")}, which is not one of the candidates. Model text: “{s.raw}”</Alert>}
      {s.status === "none" && <Typography variant="body2">The model named no usable SKU: “{s.raw}”</Typography>}
      {s.status === "unavailable" && <Typography variant="body2">Model unavailable: {s.message}</Typography>}
      {small && <Typography variant="caption" display="block" color="warning.main" data-testid="tier-label">{s.tier === "simulated" ? "Simulated wrong answer." : `Answered by a small ${s.tier} model: ${s.label}`}</Typography>}
    </Box>
  );
}

function Candidates({ row }: { row: Row }) {
  const [pick, setPick] = useState<string | null>(null);
  if (!row.candidates.length) return null;
  return (
    <Box>
      <Typography variant="caption" sx={{ fontWeight: 600 }}>{row.class === "matched" ? "Matched SKU" : "Candidates"}</Typography>
      {row.candidates.map((c) => (
        <Stack key={c.id} direction="row" alignItems="center" spacing={1} sx={{ py: 0.3 }}>
          <Typography variant="body2" sx={{ flex: 1, fontSize: 12 }}>{c.id}<br /><span style={{ color: "#666" }}>{c.label}, ${c.price}, {c.stock} in stock</span></Typography>
          {row.class !== "matched" || row.override ? (
            <Button size="small" variant="outlined" data-testid={`choose-${c.id}`} onClick={() => setPick(c.id)}>Choose</Button>
          ) : null}
        </Stack>
      ))}
      {row.override && <Alert severity="success" sx={{ mt: 1 }} data-testid="override-note">Overridden by {row.override.by}: {row.override.reason}</Alert>}
      <OverrideDialog row={row} sku={pick} onClose={() => setPick(null)} />
    </Box>
  );
}

function OverrideDialog({ row, sku, onClose }: { row: Row; sku: string | null; onClose: () => void }) {
  const sid = useAtomValue(sidAtom);
  const text = useAtomValue(textAtom);
  const provider = useAtomValue(providerAtom);
  const setAnalysis = useSetAtom(analysisAtom);
  const setError = useSetAtom(errorAtom);
  const [reason, setReason] = useState("");
  const save = async () => {
    try {
      await api.override(sid, text, row.text, sku!, reason);
      setAnalysis(await api.analyze(sid, text, provider === "llm" ? "llm" : "offline", false));
      setReason(""); onClose();
    } catch (e) { setError(String((e as Error).message)); }
  };
  return (
    <Dialog open={!!sku} onClose={onClose} maxWidth="xs" fullWidth>
      <DialogTitle>Approve {sku} for “{row.text}”</DialogTitle>
      <DialogContent>
        <TextField autoFocus fullWidth margin="dense" label="Reason (recorded in the audit log)" value={reason}
          onChange={(e) => setReason(e.target.value)} inputProps={{ "data-testid": "override-reason" }} />
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={reason.trim().length < 3} onClick={save} data-testid="override-save">Approve</Button>
      </DialogActions>
    </Dialog>
  );
}
