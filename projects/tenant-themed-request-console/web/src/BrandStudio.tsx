import { Alert, Button, Stack, TextField, Typography } from "@mui/material";
import { useState } from "react";
import type { ThemeTokens } from "./api";
import { themeChecks } from "./theme";

interface Props {
  tokens: ThemeTokens;
  apply: (t: ThemeTokens) => void;
  reset: () => void;
}

export function BrandStudio({ tokens, apply, reset }: Props) {
  const [draft, setDraft] = useState(tokens);
  const checks = themeChecks(draft);
  const ok = checks.every((c) => c.ok);
  const set = (patch: Partial<ThemeTokens>) => setDraft({ ...draft, ...patch });
  return (
    <Stack spacing={2}>
      <h2 style={{ margin: 0, fontSize: "1.15rem" }}>Brand of this organisation</h2>
      <Typography variant="body2">
        A brand is a few values, not a copy of the code. Colours that would make text hard to read
        cannot be applied. Changes stay in your browser.
      </Typography>
      <TextField type="color" label="Main colour" value={draft.primary} onChange={(e) => set({ primary: e.target.value })} />
      <TextField type="color" label="Second colour" value={draft.secondary} onChange={(e) => set({ secondary: e.target.value })} />
      <TextField select label="Corners" value={draft.radius} slotProps={{ select: { native: true } }}
        onChange={(e) => set({ radius: Number(e.target.value) })}>
        {[0, 4, 14].map((r) => <option key={r} value={r}>{r === 0 ? "Square" : r === 4 ? "Slightly round" : "Round"}</option>)}
      </TextField>
      <TextField select label="Spacing" value={draft.density} slotProps={{ select: { native: true } }}
        onChange={(e) => set({ density: e.target.value as ThemeTokens["density"] })}>
        <option value="comfortable">Comfortable</option>
        <option value="compact">Compact</option>
      </TextField>
      <Button variant="outlined" onClick={() => set({ primary: "#ffd54a" })}>Try a pale yellow</Button>
      <ul aria-label="Contrast checks" style={{ margin: 0, paddingLeft: 20 }}>
        {checks.map((c) => (
          <li key={c.label}>
            {c.ok ? "✓ Passes" : "✕ Fails"}: {c.label}, {c.ratio.toFixed(1)} to 1
          </li>
        ))}
      </ul>
      <div role="status">
        {!ok && <Alert severity="error" role="presentation">Not applied: text needs at least 4.5 to 1.</Alert>}
      </div>
      <Stack direction="row" spacing={1}>
        <Button disabled={!ok} onClick={() => apply(draft)}>Apply brand</Button>
        <Button variant="text" onClick={() => { reset(); }}>Reset</Button>
      </Stack>
    </Stack>
  );
}
