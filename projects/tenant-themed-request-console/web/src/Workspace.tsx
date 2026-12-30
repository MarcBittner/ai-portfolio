import { Alert, Box, Button, Card, CardContent, Stack, TextField, Typography } from "@mui/material";
import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type Interaction, type Outcome, type RequestView, type RoleId } from "./api";
import { ContractForm } from "./kit/ContractForm";
import { RequestCard } from "./kit/RequestCard";

const HEADING: Record<RoleId, string> = {
  member: "Your requests",
  partner: "Requests your pharmacy filed",
  staff: "Review queue",
};

function Decide({ request, tenant, done }: { request: RequestView; tenant: string; done: (m: string) => void }) {
  const [note, setNote] = useState("");
  const [error, setError] = useState<ApiError | null>(null);
  async function decide(decision: "approve" | "decline") {
    try {
      const out = await api<Outcome>(`${tenant}/interactions/exception.decide`, "staff",
        { request_id: request.id, decision, note });
      done(out.message);
    } catch (e) {
      setError(e as ApiError);
    }
  }
  return (
    <Stack spacing={1}>
      <TextField label={`Reason given to the member (${request.id})`} value={note}
        onChange={(e) => setNote(e.target.value)} error={!!error} helperText={error?.message}
        slotProps={{ htmlInput: { maxLength: 200 } }} />
      <Stack direction="row" spacing={1}>
        <Button onClick={() => decide("approve")}>Approve {request.id}</Button>
        <Button variant="outlined" color="error" onClick={() => decide("decline")}>Decline {request.id}</Button>
      </Stack>
    </Stack>
  );
}

export function Workspace({ tenant, role }: { tenant: string; role: RoleId }) {
  const [interactions, setInteractions] = useState<Interaction[] | null>(null);
  const [requests, setRequests] = useState<RequestView[] | null>(null);
  const [failed, setFailed] = useState("");
  const [announce, setAnnounce] = useState("");

  const load = useCallback(async () => {
    try {
      const [i, r] = await Promise.all([
        api<Interaction[]>(`${tenant}/interactions`, role),
        api<RequestView[]>(`${tenant}/requests`, role),
      ]);
      setInteractions(i);
      setRequests(r);
      setFailed("");
    } catch (e) {
      setFailed((e as Error).message);
    }
  }, [tenant, role]);

  useEffect(() => { void load(); }, [load]);

  if (failed) {
    return <Alert severity="error" action={<Button onClick={load}>Try again</Button>}>{failed}</Alert>;
  }
  if (!interactions || !requests) return <Typography role="status">Loading…</Typography>;

  const forms = interactions.filter((i) => i.id !== "exception.decide");
  return (
    <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, alignItems: "start" }}>
      <Stack spacing={2} sx={{ order: { xs: role === "staff" ? 2 : 1, md: 1 } }}>
        {forms.map((i) => (
          <Card key={i.id}>
            <CardContent>
              <ContractForm interaction={i} onDone={() => void load()}
                submit={(payload) => api<Outcome>(`${tenant}/interactions/${i.id}`, role, payload)} />
            </CardContent>
          </Card>
        ))}
      </Stack>
      <Box component="section" aria-labelledby="requests-heading" sx={{ order: { xs: role === "staff" ? 1 : 2, md: 2 } }}>
        <h2 id="requests-heading" style={{ marginTop: 0, fontSize: "1.15rem" }}>{HEADING[role]}</h2>
        <div role="status">{announce && <Alert severity="success" role="presentation" sx={{ mb: 1 }}>{announce}</Alert>}</div>
        {requests.length === 0
          ? <Typography>No requests here yet.</Typography>
          : (
            <Stack component="ul" spacing={1} sx={{ listStyle: "none", p: 0, m: 0 }}>
              {requests.map((r) => (
                <RequestCard key={r.id} request={r}>
                  {role === "staff" && r.status === "pending" &&
                    <Decide request={r} tenant={tenant} done={(m) => { setAnnounce(m); void load(); }} />}
                </RequestCard>
              ))}
            </Stack>
          )}
      </Box>
    </Box>
  );
}
