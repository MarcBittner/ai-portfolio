import { useCallback, useEffect, useState } from "react";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

import { api } from "../api";
import { outcomeTone, shortTime } from "../format";
import type { Meta, TraceEvent, WebhookResult, WebhookRow } from "../types";

interface Props {
  meta: Meta;
  onChanged: () => void;
}

export default function IntegrationsScreen({ meta, onChanged }: Props) {
  const [events, setEvents] = useState<TraceEvent[]>([]);
  const [webhooks, setWebhooks] = useState<WebhookRow[]>([]);
  const [result, setResult] = useState<WebhookResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [eventResponse, webhookResponse] = await Promise.all([api.events(), api.webhooks()]);
      setEvents(eventResponse.events);
      setWebhooks(webhookResponse.webhooks);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function sendWebhook() {
    setBusy(true);
    setError("");
    try {
      const response = await api.simulateWebhook();
      setResult(response);
      await load();
      onChanged();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Stack spacing={2}>
      <Card>
        <CardContent>
          <Typography variant="h2" gutterBottom>
            Service topology
          </Typography>
          <div className="topology" data-testid="topology">
            <div className="node core">React + Material UI</div>
            <span className="arrow">→</span>
            <div className="node core">Django REST API (:8080)</div>
            <span className="arrow">→</span>
            <div className="node">PostgreSQL</div>
            <span className="arrow">→</span>
            <div className="node core">connector microservice (:8090)</div>
            <span className="arrow">→</span>
            {meta.systems.map((system) => (
              <div className="node" key={system.system} title={system.role}>
                {system.system}
              </div>
            ))}
          </div>
          <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
            The Django API never imports external-system code: every adapter is called over HTTP on its own port, with a
            shared request id and one trace row per attempt.
          </Typography>
        </CardContent>
      </Card>

      <div className="two-col">
        <Card>
          <CardContent>
            <Stack spacing={2}>
              <div>
                <Typography variant="h2">3. Employer feed webhook</Typography>
                <Typography variant="body2" color="text.secondary">
                  The employer HR system posts a signed coverage update for M-1003 (Priya Raman): coverage_start becomes
                  2025-11-01. Send the same event id twice to see the idempotent replay.
                </Typography>
              </div>
              <div>
                <Button variant="contained" onClick={sendWebhook} disabled={busy} data-testid="webhook-send">
                  {busy ? "Sending…" : "Send employer-feed webhook"}
                </Button>
              </div>
              {error && <Alert severity="error">{error}</Alert>}
              {result && (
                <Alert severity={result.status === "duplicate" ? "info" : "success"} data-testid="webhook-result">
                  <strong>{result.status}</strong> for event {result.event_id}
                  {result.summary ? ` — ${result.summary}` : ""}
                  {result.note ? `. ${result.note}` : ""}
                </Alert>
              )}
              <div>
                <Typography variant="h3" gutterBottom>
                  Webhook inbox (X-Event-Id is unique in PostgreSQL)
                </Typography>
                <table className="plain-table" data-testid="webhooks-table">
                  <thead>
                    <tr>
                      <th>Event id</th>
                      <th>Type</th>
                      <th>Signature</th>
                      <th>Summary</th>
                      <th>Received</th>
                    </tr>
                  </thead>
                  <tbody>
                    {webhooks.map((row) => (
                      <tr key={row.event_id}>
                        <td className="mono">{row.event_id}</td>
                        <td>{row.event_type}</td>
                        <td>
                          <Chip size="small" label={row.signature_valid ? "valid HMAC" : "invalid"} color={row.signature_valid ? "success" : "error"} />
                        </td>
                        <td>{row.summary}</td>
                        <td>{shortTime(row.received_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Stack>
          </CardContent>
        </Card>

        <Card>
          <CardContent>
            <Typography variant="h2" gutterBottom>
              Integration event log (last 40 calls)
            </Typography>
            <table className="trace-table" data-testid="events-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Service</th>
                  <th>Endpoint</th>
                  <th>Matter</th>
                  <th>Try</th>
                  <th>Status</th>
                  <th>ms</th>
                  <th>Outcome</th>
                </tr>
              </thead>
              <tbody>
                {events.map((row) => (
                  <tr key={row.id}>
                    <td>{row.id}</td>
                    <td>{row.service}</td>
                    <td className="mono">{row.endpoint}</td>
                    <td className="mono">{row.matter_code || "—"}</td>
                    <td>{row.attempt}</td>
                    <td>{row.status_code || "—"}</td>
                    <td>{row.latency_ms}</td>
                    <td>
                      <Chip size="small" label={row.outcome} color={outcomeTone(row.outcome)} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      </div>
    </Stack>
  );
}
