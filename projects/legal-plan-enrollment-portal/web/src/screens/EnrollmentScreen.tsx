import { useCallback, useEffect, useState } from "react";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import FormControlLabel from "@mui/material/FormControlLabel";
import Radio from "@mui/material/Radio";
import RadioGroup from "@mui/material/RadioGroup";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

import { api } from "../api";
import type { ElectionResult, EnrollmentOverview, Meta } from "../types";

interface Props {
  meta: Meta;
  onChanged: () => void;
}

const FAULTS = [
  { value: "none", label: "Payroll answers normally" },
  { value: "transient", label: "One transient failure, then up" },
  { value: "outage", label: "Payroll outage" },
];

export default function EnrollmentScreen({ meta, onChanged }: Props) {
  const [overview, setOverview] = useState<EnrollmentOverview | null>(null);
  const [memberId, setMemberId] = useState("M-1003");
  const [planCode, setPlanCode] = useState("GOLD");
  const [fault, setFault] = useState("none");
  const [result, setResult] = useState<ElectionResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setOverview(await api.enrollment());
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const member = meta.members.find((m) => m.employee_id === memberId);
  const window = overview?.windows.find((w) => w.group_code === member?.group_code);

  async function submit() {
    setBusy(true);
    setError("");
    try {
      setResult(await api.elect(memberId, planCode, fault));
      await load();
      onChanged();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="two-col">
      <Card>
        <CardContent>
          <Stack spacing={2}>
            <div>
              <Typography variant="h2">Take a plan election</Typography>
              <Typography variant="body2" color="text.secondary">
                Each employer opens its own enrollment window. The API checks the window and the member in PostgreSQL,
                then asks the payroll microservice to set the premium deduction before the plan is changed.
              </Typography>
            </div>
            <div>
              <Typography variant="h3" gutterBottom>
                Member
              </Typography>
              <RadioGroup value={memberId} onChange={(e) => setMemberId(e.target.value)} aria-label="Enrollee">
                <div className="radio-list">
                  {meta.members.map((m) => (
                    <FormControlLabel
                      key={m.employee_id}
                      value={m.employee_id}
                      control={<Radio size="small" />}
                      label={`${m.employee_id} ${m.name} — now ${m.plan_name}, ${m.employer_group}`}
                    />
                  ))}
                </div>
              </RadioGroup>
            </div>
            <div>
              <Typography variant="h3" gutterBottom>
                Plan to elect
              </Typography>
              <RadioGroup value={planCode} onChange={(e) => setPlanCode(e.target.value)} aria-label="Plan">
                {overview?.plans.map((p) => (
                  <FormControlLabel
                    key={p.code}
                    value={p.code}
                    control={<Radio size="small" />}
                    label={`${p.name} — $${p.monthly_premium} a month`}
                  />
                ))}
              </RadioGroup>
            </div>
            <div>
              <Typography variant="h3" gutterBottom>
                Payroll system
              </Typography>
              <RadioGroup value={fault} onChange={(e) => setFault(e.target.value)} aria-label="Payroll condition">
                {FAULTS.map((f) => (
                  <FormControlLabel key={f.value} value={f.value} control={<Radio size="small" />} label={f.label} />
                ))}
              </RadioGroup>
            </div>
            <Button variant="contained" onClick={submit} disabled={busy || !overview} data-testid="election-submit">
              {busy ? "Submitting…" : "Submit election"}
            </Button>
            {error && <Alert severity="error">{error}</Alert>}
          </Stack>
        </CardContent>
      </Card>

      <Stack spacing={2}>
        <Card>
          <CardContent>
            <Typography variant="h2" gutterBottom>
              Employer enrollment windows{overview ? ` (today ${overview.today})` : ""}
            </Typography>
            <table className="plain-table" data-testid="windows-table">
              <thead>
                <tr>
                  <th>Employer</th>
                  <th>Window</th>
                  <th>State</th>
                </tr>
              </thead>
              <tbody>
                {overview?.windows.map((w) => (
                  <tr key={w.group_code} className={w.group_code === member?.group_code ? "row-selected" : undefined}>
                    <td>{w.group_name}</td>
                    <td>
                      {w.opens_on} to {w.closes_on}
                    </td>
                    <td>
                      <Chip
                        size="small"
                        label={w.state === "open" ? `open, ${w.days_left} days left` : w.state}
                        color={w.state === "open" ? "success" : "default"}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {member && window && (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                {member.name} works for {window.group_name}: window {window.state}.
              </Typography>
            )}
          </CardContent>
        </Card>

        {result && (
          <Card data-testid="election-result">
            <CardContent>
              <Alert severity={result.accepted ? "success" : "warning"}>
                <strong>{result.accepted ? "Election accepted" : "Election refused"}</strong> for {result.employee_id} → {result.plan_code}
                {result.reasons.length > 0 && (
                  <ul>
                    {result.reasons.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                )}
                {result.election && (
                  <Typography variant="body2" sx={{ mt: 1 }}>
                    {result.election.from_plan} → {result.election.to_plan}, ${result.election.monthly_premium} a month,
                    payroll entry {result.election.payroll_entry_id}, effective {result.election.effective_on}.
                  </Typography>
                )}
              </Alert>
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Request {result.request_id}. Every payroll attempt is on the Integrations tab.
              </Typography>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardContent>
            <Typography variant="h2" gutterBottom>
              Recent elections
            </Typography>
            {overview && overview.elections.length === 0 ? (
              <Typography variant="body2" color="text.secondary">
                None yet. Submit one on the left.
              </Typography>
            ) : (
              <ul className="plain-list">
                {overview?.elections.map((e) => (
                  <li key={e.id}>
                    {e.employee_id}: {e.from_plan} → {e.to_plan}, ${e.monthly_premium} a month, effective {e.effective_on}
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </Stack>
    </div>
  );
}
