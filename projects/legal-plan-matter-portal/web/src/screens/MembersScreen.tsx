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
import Typography from "@mui/material/Typography";

import { api } from "../api";
import type { EligibilityResult, Meta } from "../types";

interface Props {
  meta: Meta;
  onChanged: () => void;
}

export default function MembersScreen({ meta, onChanged }: Props) {
  const [memberId, setMemberId] = useState("M-1001");
  const [matterType, setMatterType] = useState("will_estate");
  const [result, setResult] = useState<EligibilityResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const member = meta.members.find((m) => m.employee_id === memberId);

  async function run() {
    setBusy(true);
    setError("");
    try {
      const response = await api.eligibility(memberId, matterType);
      setResult(response);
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
              <Typography variant="h2">1. Check member eligibility</Typography>
              <Typography variant="body2" color="text.secondary">
                Pick a member. The API asks the employer HR feed microservice for employment status, then applies the
                plan rule stored in PostgreSQL.
              </Typography>
            </div>
            <div>
              <Typography variant="h3" gutterBottom>
                Member
              </Typography>
              <RadioGroup value={memberId} onChange={(e) => setMemberId(e.target.value)} aria-label="Member">
                <div className="radio-list">
                  {meta.members.map((m) => (
                    <FormControlLabel
                      key={m.employee_id}
                      value={m.employee_id}
                      control={<Radio size="small" />}
                      label={`${m.employee_id} ${m.name} — ${m.plan_name}, ${m.employer_group} (${m.status})`}
                    />
                  ))}
                </div>
              </RadioGroup>
            </div>
            <div>
              <Typography variant="h3" gutterBottom>
                Matter type
              </Typography>
              <RadioGroup value={matterType} onChange={(e) => setMatterType(e.target.value)} aria-label="Matter type">
                {meta.matter_types.map((t) => (
                  <FormControlLabel key={t.code} value={t.code} control={<Radio size="small" />} label={t.label} />
                ))}
              </RadioGroup>
            </div>
            <Button variant="contained" onClick={run} disabled={busy} data-testid="eligibility-run">
              {busy ? "Checking…" : "Verify eligibility"}
            </Button>
            {error && <Alert severity="error">{error}</Alert>}
          </Stack>
        </CardContent>
      </Card>

      <Stack spacing={2}>
        {member && (
          <Card>
            <CardContent>
              <Typography variant="h2" gutterBottom>
                Plan rules for {member.name}
              </Typography>
              <Typography variant="body2" color="text.secondary" gutterBottom>
                {member.plan_name} · {member.employer_group} · coverage start {member.coverage_start} · state{" "}
                {member.state}
              </Typography>
              <table className="plain-table">
                <thead>
                  <tr>
                    <th>Matter type</th>
                    <th>Coverage</th>
                    <th>Waiting period</th>
                  </tr>
                </thead>
                <tbody>
                  {member.coverages.map((row) => (
                    <tr key={row.matter_type}>
                      <td>{row.label}</td>
                      <td>{row.coverage_percent}%</td>
                      <td>{row.waiting_days === 0 ? "none" : `${row.waiting_days} days`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}

        {result && (
          <Card data-testid="eligibility-result">
            <CardContent>
              <Stack spacing={1.5}>
                <Alert severity={result.eligible ? "success" : "warning"}>
                  <strong>{result.eligible ? "Eligible" : "Not eligible"}</strong> for {result.matter_label}
                  {result.reasons.length > 0 && (
                    <ul>
                      {result.reasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  )}
                </Alert>
                <Stack direction="row" spacing={1} flexWrap="wrap">
                  <Chip label={`Coverage ${result.coverage_percent}%`} size="small" />
                  <Chip label={`Waiting period ${result.waiting_days} days`} size="small" />
                  <Chip label={`Enrolled ${result.days_enrolled} days`} size="small" />
                  <Chip
                    label={`Employer feed: ${String(result.feed.status ?? "unavailable")} / ${String(result.feed.plan_code ?? "—")}`}
                    size="small"
                    variant="outlined"
                  />
                </Stack>
                <Typography variant="body2" color="text.secondary" className="mono">
                  request {result.request_id}
                </Typography>
              </Stack>
            </CardContent>
          </Card>
        )}
      </Stack>
    </div>
  );
}
