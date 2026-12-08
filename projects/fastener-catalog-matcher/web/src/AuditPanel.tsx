import { Alert, Card, CardContent, Chip, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography } from "@mui/material";
import { useAtom, useAtomValue } from "jotai";
import { useEffect } from "react";
import { api } from "./api";
import { auditAtom, sidAtom } from "./state";

export default function AuditPanel() {
  const sid = useAtomValue(sidAtom);
  const [audit, setAudit] = useAtom(auditAtom);
  useEffect(() => { api.audit(sid).then(setAudit); }, []);
  if (!audit) return <Typography>Loading…</Typography>;
  return (
    <Card data-testid="audit"><CardContent>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1 }}>
        <Typography variant="subtitle2" sx={{ flex: 1 }}>Every analysis, model drop, override and refusal in this session</Typography>
        <Chip size="small" color={audit.chain_ok ? "success" : "error"} label={audit.chain_ok ? "hash chain intact" : "hash chain BROKEN"} />
      </Stack>
      {audit.entries.length === 0 && <Alert severity="info">Nothing yet. Analyze an RFQ first.</Alert>}
      <Table size="small"><TableHead><TableRow><TableCell>Time</TableCell><TableCell>Action</TableCell><TableCell>Detail</TableCell><TableCell>Hash</TableCell></TableRow></TableHead>
        <TableBody>{audit.entries.map((e) => (
          <TableRow key={e.hash}><TableCell>{new Date(e.ts * 1000).toLocaleTimeString()}</TableCell><TableCell>{e.action}</TableCell>
            <TableCell sx={{ fontFamily: "ui-monospace, monospace", fontSize: 12 }}>{JSON.stringify(e.detail)}</TableCell><TableCell>{e.hash}</TableCell></TableRow>
        ))}</TableBody></Table>
    </CardContent></Card>
  );
}
