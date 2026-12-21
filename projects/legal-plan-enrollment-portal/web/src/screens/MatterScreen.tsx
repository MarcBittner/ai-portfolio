import { useState } from "react";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import FormControlLabel from "@mui/material/FormControlLabel";
import Radio from "@mui/material/Radio";
import RadioGroup from "@mui/material/RadioGroup";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";

import { api } from "../api";
import { money, outcomeTone, shortTime, statusLabel, statusTone } from "../format";
import type { Matter, Meta, TraceEvent } from "../types";

interface Props {
  meta: Meta;
  matters: Matter[];
  onChanged: () => void;
}

export function TraceTable({ trace }: { trace: TraceEvent[] }) {
  if (trace.length === 0) {
    return (
      <Typography variant="body2" color="text.secondary">
        No integration calls yet.
      </Typography>
    );
  }
  return (
    <table className="trace-table">
      <thead>
        <tr>
          <th>#</th>
          <th>Service</th>
          <th>Endpoint</th>
          <th>Try</th>
          <th>Status</th>
          <th>ms</th>
          <th>Outcome</th>
          <th>Detail</th>
        </tr>
      </thead>
      <tbody>
        {trace.map((row) => (
          <tr key={row.id}>
            <td>{row.id}</td>
            <td>{row.service}</td>
            <td className="mono">{row.endpoint}</td>
            <td>{row.attempt}</td>
            <td>{row.status_code || "—"}</td>
            <td>{row.latency_ms}</td>
            <td>
              <Chip size="small" label={row.outcome} color={outcomeTone(row.outcome)} />
            </td>
            <td>{row.detail}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function MatterScreen({ meta, matters, onChanged }: Props) {
  const [memberId, setMemberId] = useState("M-1001");
  const [matterType, setMatterType] = useState("will_estate");
  const [description, setDescription] = useState("Draft will and powers of attorney after a move");
  const [providerFault, setProviderFault] = useState("transient");
  const [result, setResult] = useState<Matter | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const response = await api.createMatter({ member_id: memberId, matter_type: matterType, description, provider_fault: providerFault });
      setResult(response.matter);
      onChanged();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  }

  async function retry() {
    if (!result) return;
    setBusy(true);
    setError("");
    try {
      const response = await api.retryMatter(result.code, "none");
      setResult(response.matter);
      onChanged();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Stack spacing={2}>
      <div className="two-col">
        <Card>
          <CardContent>
            <form onSubmit={submit}>
              <Stack spacing={2}>
                <div>
                  <Typography variant="h2">2. Open a legal matter</Typography>
                  <Typography variant="body2" color="text.secondary">
                    One API call orchestrates five external systems as a microservice: eligibility, attorney slot,
                    document packet, billing ledger and member notice.
                  </Typography>
                </div>
                <div>
                  <Typography variant="h3" gutterBottom>
                    Member
                  </Typography>
                  <RadioGroup value={memberId} onChange={(e) => setMemberId(e.target.value)} aria-label="Matter member">
                    <div className="radio-list">
                      {meta.members.map((m) => (
                        <FormControlLabel
                          key={m.employee_id}
                          value={m.employee_id}
                          control={<Radio size="small" />}
                          label={`${m.employee_id} ${m.name} (${m.plan_name})`}
                        />
                      ))}
                    </div>
                  </RadioGroup>
                </div>
                <div>
                  <Typography variant="h3" gutterBottom>
                    Matter type
                  </Typography>
                  <RadioGroup value={matterType} onChange={(e) => setMatterType(e.target.value)} aria-label="Matter kind">
                    {meta.matter_types.map((t) => (
                      <FormControlLabel key={t.code} value={t.code} control={<Radio size="small" />} label={t.label} />
                    ))}
                  </RadioGroup>
                </div>
                <TextField
                  label="What does the member need?"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  multiline
                  minRows={2}
                  size="small"
                />
                <div>
                  <Typography variant="h3" gutterBottom>
                    Provider directory condition
                  </Typography>
                  <RadioGroup value={providerFault} onChange={(e) => setProviderFault(e.target.value)} aria-label="Provider directory condition">
                    <FormControlLabel value="none" control={<Radio size="small" />} label="Healthy" />
                    <FormControlLabel value="transient" control={<Radio size="small" />} label="One transient failure, then up" />
                    <FormControlLabel value="outage" control={<Radio size="small" />} label="Outage (all retries fail)" />
                  </RadioGroup>
                </div>
                <Button type="submit" variant="contained" disabled={busy} data-testid="matter-submit">
                  {busy ? "Submitting…" : "Submit matter"}
                </Button>
                {error && <Alert severity="error">{error}</Alert>}
              </Stack>
            </form>
          </CardContent>
        </Card>

        <Stack spacing={2}>
          {result && (
            <Card data-testid="matter-result">
              <CardContent>
                <Stack spacing={1.5}>
                  <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                    <Typography variant="h2">{result.code}</Typography>
                    <Chip label={statusLabel(result.status)} color={statusTone(result.status)} size="small" />
                    <Typography variant="body2" color="text.secondary">
                      {result.member_name} · {result.matter_label} · {result.plan_name}
                    </Typography>
                  </Stack>

                  {result.status === "not_eligible" && (
                    <Alert severity="warning">
                      <strong>Not eligible — stopped before any external booking.</strong>
                      <ul>
                        {result.reasons.map((reason) => (
                          <li key={reason}>{reason}</li>
                        ))}
                      </ul>
                    </Alert>
                  )}

                  {result.status === "integration_failed" && (
                    <Alert severity="error">
                      <strong>Integration failed at {result.failed_step}.</strong> {result.error_detail}
                      <div style={{ marginTop: 8 }}>
                        <Button variant="outlined" size="small" onClick={retry} disabled={busy} data-testid="matter-retry">
                          Retry from the failed step
                        </Button>
                      </div>
                    </Alert>
                  )}

                  {result.status === "scheduled" && (
                    <>
                      <Alert severity="success">
                        Scheduled with {result.attorney} ({result.law_firm}) — {result.slot}
                      </Alert>
                      <Stack direction="row" spacing={1} flexWrap="wrap">
                        <Chip size="small" label={`Coverage ${result.coverage_percent}%`} />
                        <Chip size="small" label={`Booking ${result.booking_ref}`} variant="outlined" />
                        <Chip size="small" label={`Packet ${result.packet_id}`} variant="outlined" />
                        <Chip size="small" label={`Billing ${result.billing_entry_id}`} variant="outlined" />
                        <Chip size="small" label={`Notice ${result.notification_id}`} variant="outlined" />
                      </Stack>
                      <div>
                        <Typography variant="h3" gutterBottom>
                          Documents in the packet
                        </Typography>
                        <Stack direction="row" spacing={1} flexWrap="wrap">
                          {result.documents.map((doc) => (
                            <Chip key={doc} size="small" label={doc} />
                          ))}
                        </Stack>
                      </div>
                      <table className="plain-table">
                        <tbody>
                          <tr>
                            <th>Gross fee</th>
                            <td>{money(result.gross_fee)}</td>
                            <th>Plan pays</th>
                            <td>{money(result.plan_pays)}</td>
                            <th>Member pays</th>
                            <td>{money(result.member_due)}</td>
                          </tr>
                        </tbody>
                      </table>
                    </>
                  )}
                  <Typography variant="body2" color="text.secondary" className="mono">
                    request {result.request_id}
                  </Typography>
                </Stack>
              </CardContent>
            </Card>
          )}

          {result && (
            <Card data-testid="matter-trace">
              <CardContent>
                <Typography variant="h2" gutterBottom>
                  Integration trace for {result.code}
                </Typography>
                <TraceTable trace={result.trace} />
              </CardContent>
            </Card>
          )}
        </Stack>
      </div>

      <Card>
        <CardContent>
          <Typography variant="h2" gutterBottom>
            Recent matters
          </Typography>
          <table className="plain-table" data-testid="matters-table">
            <thead>
              <tr>
                <th>Code</th>
                <th>Member</th>
                <th>Matter</th>
                <th>Status</th>
                <th>Attorney</th>
                <th>Member pays</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {matters.map((m) => (
                <tr key={m.code}>
                  <td className="mono">{m.code}</td>
                  <td>{m.member_name}</td>
                  <td>{m.matter_label}</td>
                  <td>
                    <Chip size="small" label={statusLabel(m.status)} color={statusTone(m.status)} />
                  </td>
                  <td>{m.attorney || "—"}</td>
                  <td>{money(m.member_due)}</td>
                  <td>{shortTime(m.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </Stack>
  );
}
