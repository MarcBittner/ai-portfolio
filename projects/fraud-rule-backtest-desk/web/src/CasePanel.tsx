import {
  Alert, Box, Button, Chip, Paper, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow,
  TextField, Typography,
} from "@mui/material";
import { useState } from "react";
import { Case, call, money } from "./api";

export function CasePanel({ item, onChange }: { item: Case; onChange: (c: Case) => void }) {
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const cited = new Set(item.checks.filter((c) => c.flagged).flatMap((c) => c.evidence));
  const decide = (decision: "escalate" | "close") =>
    call<Case>(`/api/cases/${item.account_id}/decision`, { decision, note })
      .then((c) => { setError(""); onChange(c); })
      .catch((e: Error) => setError(e.message));

  return (
    <Paper id="case" sx={{ p: 2 }}>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center">
        <Typography variant="h6">4. Case {item.account_id}</Typography>
        <Chip label={item.segment} />
        <Chip label={`Status: ${item.status}`} color={item.status === "open" ? "warning" : "success"} />
      </Stack>
      <Typography variant="body2" color="text.secondary">Opened by rule: {item.rule_name}</Typography>
      <Alert severity={item.recommendation === "escalate" ? "error" : "success"} sx={{ my: 1.5 }}>
        Recommendation: <b>{item.recommendation === "escalate" ? "escalate" : "close as false positive"}</b>. {item.reason}
      </Alert>
      {item.checks.map((c) => (
        <Box key={c.check} sx={{ mb: 1 }}>
          <Typography variant="subtitle2">{c.flagged ? "⚠ " : "✓ "}{c.check}</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: "anywhere" }}>
            {c.finding}{c.flagged && c.evidence.length > 0 && ` Evidence: ${c.evidence.join(", ")}`}
          </Typography>
        </Box>
      ))}
      <TableContainer sx={{ maxHeight: 280, my: 1.5 }}>
        <Table size="small" stickyHeader>
          <TableHead>
            <TableRow>{["Transaction", "When", "Type", "Amount", "Counterparty", "Device"].map((h) => <TableCell key={h}>{h}</TableCell>)}</TableRow>
          </TableHead>
          <TableBody>
            {item.transactions.map((t) => (
              <TableRow key={t.id} selected={cited.has(t.id)}>
                <TableCell>{t.id}</TableCell><TableCell sx={{ whiteSpace: "nowrap" }}>{t.when}</TableCell>
                <TableCell>{t.kind.replace("_", " ")}</TableCell><TableCell align="right">{money(t.amount)}</TableCell>
                <TableCell>{t.counterparty}</TableCell><TableCell>{t.device}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      <TextField fullWidth size="small" label="Investigator note" value={note} onChange={(e) => setNote(e.target.value)}
        helperText="Required (10+ characters) when you overrule the recommendation" />
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mt: 1 }}>
        <Button variant="contained" color="error" onClick={() => decide("escalate")}>Escalate and draft filing</Button>
        <Button variant="outlined" onClick={() => decide("close")}>Close as false positive</Button>
      </Stack>
      {error && <Alert severity="warning" sx={{ mt: 1 }}>{error}</Alert>}
      {item.filing && (
        <Box sx={{ mt: 2 }}>
          <Typography variant="subtitle1">Suspicious activity report, draft</Typography>
          <Box component="pre" sx={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", bgcolor: "grey.100", p: 1.5, fontSize: 12 }}>
            {item.filing}
          </Box>
        </Box>
      )}
    </Paper>
  );
}
