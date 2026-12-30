import { Card, CardContent, Chip, Stack, Typography } from "@mui/material";
import type { ReactNode } from "react";
import type { RequestView } from "../api";

const STATUS = {
  pending: { label: "⏳ Waiting for review", color: "default" },
  approved: { label: "✓ Approved", color: "success" },
  declined: { label: "✕ Declined", color: "error" },
} as const;

export function RequestCard({ request, children }: { request: RequestView; children?: ReactNode }) {
  const s = STATUS[request.status];
  return (
    <Card component="li">
      <CardContent>
        <Stack direction="row" spacing={1} useFlexGap flexWrap="wrap" alignItems="center">
          <Typography component="h3" fontWeight={700}>{request.id} · {request.medicine}</Typography>
          <Chip label={s.label} color={s.color} size="small" />
        </Stack>
        <Typography variant="body2">Member: {request.member}</Typography>
        {request.reason && <Typography variant="body2">Reason: {request.reason}</Typography>}
        {request.filed_by && <Typography variant="body2">Filed by: {request.filed_by}</Typography>}
        {request.note && <Typography variant="body2">Note: {request.note}</Typography>}
        {request.decision_note && <Typography variant="body2">Reviewer: {request.decision_note}</Typography>}
        <ol style={{ margin: "8px 0", paddingLeft: 20, fontSize: "0.85rem" }} aria-label={`History of ${request.id}`}>
          {request.events.map((e, i) => (
            <li key={i}>{e.text} · {new Date(e.at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}</li>
          ))}
        </ol>
        {children}
      </CardContent>
    </Card>
  );
}
