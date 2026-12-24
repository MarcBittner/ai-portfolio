import {
  Alert, AppBar, Box, Button, Chip, Container, Link, MenuItem, Paper, Stack, Table, TableBody, TableCell, TableContainer,
  TableHead, TableRow, TextField, Toolbar, Typography,
} from "@mui/material";
import { useCallback, useEffect, useState } from "react";
import { call, type Entry, type Live, type Meta, type Role, type UnitDay } from "./api";
import FireMap from "./FireMap";

const VERDICT = {
  in: { label: "In prescription", color: "success" },
  smoke: { label: "Smoke concern", color: "warning" },
  out: { label: "Out of prescription", color: "error" },
} as const;
const STATUS = { pending: "Waiting for approval", approved: "Approved", returned: "Returned" } as const;

const dayLabel = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });

function Checks({ checks, caption }: { checks: UnitDay["checks"]; caption: string }) {
  return (
    <TableContainer tabIndex={0} role="region" aria-label={caption}>
      <Table size="small" aria-label={caption}>
        <TableHead><TableRow><TableCell>Check</TableCell><TableCell>Forecast</TableCell><TableCell>Prescription</TableCell><TableCell>Result</TableCell></TableRow></TableHead>
        <TableBody>
          {checks.map((c) => (
            <TableRow key={c.label}>
              <TableCell component="th" scope="row">{c.label}</TableCell>
              <TableCell>{c.value}</TableCell>
              <TableCell>{c.limit}</TableCell>
              <TableCell sx={{ color: c.pass ? "success.main" : "error.main", fontWeight: 700 }}>{c.pass ? "Pass" : "Fail"}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

export default function App() {
  const [meta, setMeta] = useState<Meta>();
  const [day, setDay] = useState(0);
  const [role, setRole] = useState<Role>("planner");
  const [units, setUnits] = useState<UnitDay[]>([]);
  const [audit, setAudit] = useState<Entry[]>([]);
  const [selected, setSelected] = useState("BU-01");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<{ kind: "success" | "error"; text: string }>();
  const [live, setLive] = useState<{ unit: string; day: number; data?: Live; error?: string }>();
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [u, a] = await Promise.all([call<UnitDay[]>(`/units?day=${day}`, role), call<Entry[]>("/audit", role)]);
    setUnits(u);
    setAudit(a);
  }, [day, role]);

  useEffect(() => { call<Meta>("/meta", "viewer").then(setMeta, (e) => setMsg({ kind: "error", text: e.message })); }, []);
  useEffect(() => { load().catch((e) => setMsg({ kind: "error", text: e.message })); }, [load]);

  const act = async (fn: () => Promise<unknown>, done: string) => {
    setBusy(true);
    setMsg(undefined);
    try { await fn(); setNote(""); setMsg({ kind: "success", text: done }); await load(); }
    catch (e) { setMsg({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  };

  const unit = units.find((u) => u.id === selected);
  const shownLive = live && live.unit === selected && live.day === day ? live : undefined;
  const counts = (v: keyof typeof VERDICT) => units.filter((u) => u.verdict === v).length;

  const pullLive = async () => {
    const key = { unit: selected, day };
    setLive(key);
    try { setLive({ ...key, data: await call<Live>(`/units/${selected}/live?day=${day}`, role) }); }
    catch (e) { setLive({ ...key, error: (e as Error).message }); }
  };

  return (
    <>
      <Link href="#main" sx={{ position: "absolute", left: -9999, "&:focus": { left: 8, top: 8, zIndex: 2000, bgcolor: "white", p: 1 } }}>Skip to the burn units</Link>
      <AppBar position="static"><Toolbar><Typography variant="h6" component="h1">Prescribed burn window desk</Typography></Toolbar></AppBar>
      <Container component="main" id="main" maxWidth="lg" sx={{ py: 2 }}>
        <Typography sx={{ mb: 2 }}>
          Which units can be lit, on which day, without putting smoke on a school, clinic, highway or homes? Pick a burn day, open a unit,
          request ignition as the burn boss, then approve it as the fire management officer. All units and sites are invented.
        </Typography>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={2} sx={{ mb: 2 }} alignItems={{ sm: "center" }}>
          <TextField select label="Burn day" value={day} onChange={(e) => { setDay(Number(e.target.value)); setMsg(undefined); }} sx={{ minWidth: 200 }} size="small">
            {(meta?.days ?? []).map((d, i) => <MenuItem key={d} value={i}>{dayLabel(d)}</MenuItem>)}
            {!meta && <MenuItem value={0}>Loading</MenuItem>}
          </TextField>
          <TextField select label="Your role" value={role} onChange={(e) => { setRole(e.target.value as Role); setMsg(undefined); }} sx={{ minWidth: 240 }} size="small">
            <MenuItem value="planner">Burn boss</MenuItem>
            <MenuItem value="officer">Fire management officer</MenuItem>
            <MenuItem value="viewer">Read only</MenuItem>
          </TextField>
          <Typography role="status">{counts("in")} in prescription, {counts("smoke")} smoke concern, {counts("out")} out</Typography>
          <Box sx={{ flexGrow: 1 }} />
          <Button disabled={busy} onClick={() => act(() => call("/reset", role, {}), "Sample data reset")}>Reset sample data</Button>
        </Stack>
        <Box aria-live="assertive">{msg && <Alert severity={msg.kind} sx={{ mb: 2 }} onClose={() => setMsg(undefined)}>{msg.text}</Alert>}</Box>

        <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "minmax(0, 1fr)", md: "minmax(0, 1fr) minmax(0, 1fr)" } }}>
          <Paper variant="outlined"><FireMap units={units} receptors={meta?.receptors ?? []} selected={selected} onSelect={setSelected} /></Paper>
          <Paper variant="outlined">
            <TableContainer tabIndex={0} role="region" aria-label="Burn units, scrollable">
              <Table size="small" aria-label="Burn units">
                <TableHead><TableRow><TableCell>Burn unit</TableCell><TableCell align="right">Acres</TableCell><TableCell>Window</TableCell><TableCell>Request</TableCell></TableRow></TableHead>
                <TableBody>
                  {units.map((u) => (
                    <TableRow key={u.id} selected={u.id === selected}>
                      <TableCell><Button size="small" onClick={() => setSelected(u.id)} aria-pressed={u.id === selected} sx={{ textAlign: "left", textTransform: "none" }}>{u.name}</Button></TableCell>
                      <TableCell align="right">{u.acres}</TableCell>
                      <TableCell><Chip size="small" color={VERDICT[u.verdict].color} label={VERDICT[u.verdict].label} /></TableCell>
                      <TableCell>{u.request ? STATUS[u.request.status] : "None"}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </Paper>
        </Box>

        {unit && (
          <Paper variant="outlined" sx={{ p: 2, mt: 2 }} component="section" aria-label="Unit detail">
            <Typography variant="h6" component="h2">{unit.name} ({unit.id})</Typography>
            <Typography color="text.secondary" sx={{ mb: 1 }}>{unit.acres} acres, {unit.fuel}. Sample forecast for 1 pm{meta ? `, ${dayLabel(meta.days[day]!)}` : ""}.</Typography>
            <Checks checks={unit.checks} caption="Prescription checks" />
            {unit.smoke.length
              ? <Alert severity="warning" sx={{ mt: 1 }}>Smoke would drift toward {unit.smoke.map((s) => `${s.receptor} (${s.kind.toLowerCase()}, ${s.miles} mi)`).join(" and ")}.</Alert>
              : <Typography sx={{ mt: 1 }}>No smoke-sensitive site is downwind within 5 miles.</Typography>}

            <Stack spacing={1} sx={{ mt: 2 }} alignItems="flex-start">
              {unit.request && <Typography>Request: <strong>{STATUS[unit.request.status]}</strong>{unit.request.note && `. Note: ${unit.request.note}`}</Typography>}
              {role === "planner" && unit.request?.status !== "pending" && unit.request?.status !== "approved" && (
                <Button variant="contained" disabled={busy || unit.verdict === "out"} onClick={() => act(() => call("/requests", role, { unitId: unit.id, day }), `Ignition requested for ${unit.name}`)}>
                  Request ignition
                </Button>
              )}
              {role === "planner" && unit.verdict === "out" && !unit.request && <Typography variant="body2">A unit that is out of prescription cannot be requested. Try another day.</Typography>}
              {role === "officer" && unit.request?.status === "pending" && (
                <>
                  <TextField label={unit.verdict === "smoke" ? "Smoke mitigation or reason" : "Note"} value={note} onChange={(e) => setNote(e.target.value)} fullWidth multiline inputProps={{ maxLength: 500 }} />
                  <Stack direction="row" spacing={1}>
                    <Button variant="contained" color="success" disabled={busy} onClick={() => act(() => call(`/requests/${unit.request!.id}/decision`, role, { decision: "approved", note }), `${unit.name} approved`)}>Approve ignition</Button>
                    <Button variant="outlined" color="error" disabled={busy} onClick={() => act(() => call(`/requests/${unit.request!.id}/decision`, role, { decision: "returned", note }), `${unit.name} returned`)}>Return to burn boss</Button>
                  </Stack>
                </>
              )}
              <Button variant="outlined" onClick={pullLive}>Compare with the live National Weather Service forecast</Button>
            </Stack>
            <Box aria-live="polite" sx={{ mt: 1 }}>
              {shownLive && !shownLive.data && !shownLive.error && <Typography>Asking the weather service</Typography>}
              {shownLive?.error && <Alert severity="error">{shownLive.error}. The sample forecast above is unchanged.</Alert>}
              {shownLive?.data && (
                <>
                  <Typography sx={{ mt: 1 }}>Live forecast for this point at {shownLive.data.weather.hour % 12 || 12} pm: <Chip size="small" color={VERDICT[shownLive.data.verdict].color} label={VERDICT[shownLive.data.verdict].label} /> (for comparison, not used for approval)</Typography>
                  <Checks checks={shownLive.data.checks} caption="Live forecast checks" />
                </>
              )}
            </Box>
          </Paper>
        )}

        <Paper variant="outlined" sx={{ p: 2, mt: 2 }} component="section" aria-label="Decision log">
          <Typography variant="h6" component="h2">Decision log</Typography>
          {audit.length === 0 ? <Typography>Nothing yet.</Typography> : (
            <TableContainer tabIndex={0} role="region" aria-label="Decision log, scrollable">
              <Table size="small" aria-label="Decision log entries">
                <TableHead><TableRow><TableCell>Time</TableCell><TableCell>Role</TableCell><TableCell>Action</TableCell><TableCell>Detail</TableCell></TableRow></TableHead>
                <TableBody>
                  {audit.map((e) => (
                    <TableRow key={e.id}><TableCell sx={{ whiteSpace: "nowrap" }}>{new Date(e.logged_at).toLocaleTimeString()}</TableCell><TableCell>{e.actor}</TableCell><TableCell>{e.action}</TableCell><TableCell>{e.detail}</TableCell></TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </Paper>
        <Typography variant="body2" sx={{ mt: 2 }}>
          React, TypeScript, Material UI and the ArcGIS Maps SDK over a Node REST API. This copy stores requests in {meta?.database ?? "the database"}.
          The role switch is for the demo and is not a sign-in.
        </Typography>
      </Container>
    </>
  );
}
