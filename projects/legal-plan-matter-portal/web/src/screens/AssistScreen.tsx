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
import type { AssistResult, Meta } from "../types";

interface Props {
  meta: Meta;
}

const SUGGESTIONS = [
  "Does my plan cover will and estate planning?",
  "What does my plan say about contract review?",
  "What does my plan cover in total?",
];

export default function AssistScreen({ meta }: Props) {
  const [memberId, setMemberId] = useState("M-1003");
  const [question, setQuestion] = useState(SUGGESTIONS[0]);
  const [result, setResult] = useState<AssistResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function ask() {
    setBusy(true);
    setError("");
    try {
      setResult(await api.assist(memberId, question));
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
              <Typography variant="h2">4. Coverage assistant</Typography>
              <Typography variant="body2" color="text.secondary">
                The rules answer is computed from the plan rules in PostgreSQL. A short model wording is requested from
                the shared gateway and checked against those same facts before it is shown.
              </Typography>
            </div>
            <div>
              <Typography variant="h3" gutterBottom>
                Member
              </Typography>
              <RadioGroup value={memberId} onChange={(e) => setMemberId(e.target.value)} aria-label="Assistant member">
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
                Suggested questions
              </Typography>
              <Stack spacing={0.5}>
                {SUGGESTIONS.map((s) => (
                  <Button key={s} size="small" variant={question === s ? "contained" : "outlined"} onClick={() => setQuestion(s)}>
                    {s}
                  </Button>
                ))}
              </Stack>
            </div>
            <TextField label="Question" value={question} onChange={(e) => setQuestion(e.target.value)} size="small" multiline minRows={2} />
            <Button variant="contained" onClick={ask} disabled={busy} data-testid="assist-ask">
              {busy ? "Asking…" : "Ask the coverage assistant"}
            </Button>
            {error && <Alert severity="error">{error}</Alert>}
          </Stack>
        </CardContent>
      </Card>

      <Stack spacing={2}>
        {result && (
          <Card data-testid="assist-result">
            <CardContent>
              <Stack spacing={1.5}>
                <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
                  <Typography variant="h2">Answer</Typography>
                  {result.answer_source === "model" && result.model ? (
                    <>
                      <Chip size="small" color={result.model.tier === "fallback" ? "warning" : "success"} label={`model wording · tier: ${result.model.tier}`} />
                      {result.model.cached && <Chip size="small" variant="outlined" label="cached" />}
                    </>
                  ) : (
                    <Chip size="small" color="info" label="rules engine wording" />
                  )}
                </Stack>
                <Typography variant="body1" data-testid="assist-answer">
                  {result.display_answer}
                </Typography>
                {result.model && (
                  <Typography variant="body2" color="text.secondary">
                    Model: {result.model.label}
                  </Typography>
                )}
                {result.model_status !== "ok" && (
                  <Alert severity="info">Model gateway did not answer ({result.model_status}); the rules answer is shown.</Alert>
                )}
                {result.guardrail.flagged ? (
                  <Alert severity="warning">
                    Guardrail: {result.guardrail.note} Flagged: {result.guardrail.unsupported.join(", ")}. Model text: &quot;
                    {result.model?.text}&quot;
                  </Alert>
                ) : (
                  result.model && <Alert severity="success">Guardrail: {result.guardrail.note}</Alert>
                )}
                <div>
                  <Typography variant="h3" gutterBottom>
                    Rules answer (deterministic, from the plan tables)
                  </Typography>
                  <Typography variant="body2">{result.rules_answer}</Typography>
                </div>
                <div>
                  <Typography variant="h3" gutterBottom>
                    Plan facts sent with the question
                  </Typography>
                  <ul className="mono">
                    {result.facts.map((fact) => (
                      <li key={fact}>{fact}</li>
                    ))}
                  </ul>
                </div>
              </Stack>
            </CardContent>
          </Card>
        )}
      </Stack>
    </div>
  );
}
