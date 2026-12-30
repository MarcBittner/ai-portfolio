import { Alert, Box, Button, Stack, TextField } from "@mui/material";
import { type FormEvent, useId, useRef, useState } from "react";
import { ApiError, type Field, type Interaction, type Outcome } from "../api";

type Values = Record<string, string>;

export function toPayload(fields: Field[], values: Values): Record<string, unknown> {
  return Object.fromEntries(
    fields.map((f) => {
      const raw = values[f.name] ?? "";
      return [f.name, f.type === "integer" && /^-?\d+$/.test(raw.trim()) ? Number(raw) : raw];
    }),
  );
}

interface Props {
  interaction: Interaction;
  submit: (payload: Record<string, unknown>) => Promise<Outcome>;
  onDone?: (outcome: Outcome) => void;
}

/** Draws any declared interaction: the fields, the errors and the two kinds of answer. */
export function ContractForm({ interaction, submit, onDone }: Props) {
  const id = useId();
  const form = useRef<HTMLFormElement>(null);
  const initial = () =>
    Object.fromEntries(
      interaction.fields.map((f) => [
        f.name,
        f.type === "choice" ? Object.keys(f.options)[0] : f.type === "integer" ? "30" : "",
      ]),
    );
  const [values, setValues] = useState<Values>(initial);
  const [error, setError] = useState<ApiError | null>(null);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [busy, setBusy] = useState(false);

  async function send(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setOutcome(null);
    try {
      const result = await submit(toPayload(interaction.fields, values));
      setOutcome(result);
      onDone?.(result);
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError("Something went wrong.", null);
      setError(err);
      form.current?.querySelector<HTMLElement>(`[name="${err.field}"]`)?.focus();
    } finally {
      setBusy(false);
    }
  }

  return (
    <Box component="form" ref={form} onSubmit={send} noValidate aria-labelledby={`${id}-title`}>
      <Stack spacing={2}>
        <h2 id={`${id}-title`} style={{ margin: 0, fontSize: "1.15rem" }}>{interaction.title}</h2>
        {interaction.fields.map((f) => (
          <TextField
            key={f.name}
            id={`${id}-${f.name}`}
            name={f.name}
            label={f.label}
            value={values[f.name]}
            onChange={(e) => setValues({ ...values, [f.name]: e.target.value })}
            error={error?.field === f.name}
            helperText={error?.field === f.name ? error.message : undefined}
            select={f.type === "choice"}
            multiline={f.type === "text"}
            slotProps={{
              select: { native: true },
              htmlInput: f.type === "integer" ? { inputMode: "numeric" } : f.type === "text" ? { maxLength: f.max } : {},
            }}
          >
            {f.type === "choice"
              ? Object.entries(f.options).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))
              : undefined}
          </TextField>
        ))}
        <Button type="submit" disabled={busy}>
          {busy ? "Sending…" : interaction.kind === "review" ? "Send for review" : interaction.title}
        </Button>
        {error && <Alert severity="error">{error.message}</Alert>}
        <div role="status">
          {outcome && (
            <Alert severity={outcome.status === "pending" ? "info" : "success"} role="presentation">
              {outcome.message}
            </Alert>
          )}
        </div>
      </Stack>
    </Box>
  );
}
