import { Button, Card, CardContent, Stack, Typography } from "@mui/material";
import type { RoleId } from "./api";

export interface Step {
  tenant: string;
  role: RoleId;
  view: "work" | "brand";
  text: string;
}

export const STEPS: Step[] = [
  { tenant: "harbor", role: "member", view: "work",
    text: "You are a member of a sample plan. Press “Check a price” below: the answer comes at once." },
  { tenant: "harbor", role: "member", view: "work",
    text: "Some things take longer. Under “Ask for a coverage exception” press “Send for review”. It waits in “Your requests”." },
  { tenant: "harbor", role: "staff", view: "work",
    text: "Now you are benefits staff. In the queue, approve the request, or decline it with a reason." },
  { tenant: "harbor", role: "member", view: "work",
    text: "Back as the member: the same request shows the decision and its history." },
  { tenant: "juniper", role: "partner", view: "work",
    text: "Another organisation, a partner pharmacy: new brand, same code. Press “Send for review”: it sees initials only, and none of the other plan’s requests." },
  { tenant: "copper", role: "staff", view: "brand",
    text: "Brands are checked. Press “Try a pale yellow”: the contrast checks fail and it cannot be applied." },
];

export function Tour({ step, go, end }: { step: number; go: (n: number) => void; end: () => void }) {
  return (
    <Card component="section" aria-label="Guided tour" sx={{ borderColor: "primary.main", borderWidth: 2 }}>
      <CardContent>
        <Typography variant="overline">Guided tour · step {step + 1} of {STEPS.length}</Typography>
        <Typography aria-live="polite">{STEPS[step].text}</Typography>
        <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
          <Button variant="outlined" disabled={step === 0} onClick={() => go(step - 1)}>Back</Button>
          {step < STEPS.length - 1
            ? <Button onClick={() => go(step + 1)}>Next step</Button>
            : <Button onClick={end}>Finish</Button>}
          <Button variant="text" onClick={end}>Close</Button>
        </Stack>
      </CardContent>
    </Card>
  );
}
