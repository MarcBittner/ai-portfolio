import {
  Alert, Box, Button, Card, CardContent, Chip, Container, CssBaseline, Link, Stack, Table, TableBody, TableCell,
  TableContainer, TableHead, TableRow, TextField, ThemeProvider, Typography, createTheme,
} from "@mui/material";
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

interface Candidate { partId: string; mpn: string; description: string }
interface Line { index: number; ref: string; qty: number; text: string; partId: string | null; mpn: string | null; method: string; note: string; candidates: Candidate[] }
interface Alternate { partId: string; mpn: string; stock: number; price: number; allowed: boolean; reasons: string[] }
interface PartPlan {
  partId: string; mpn: string; refs: string[]; need: number; stock: number; short: number; substituteMpn: string | null;
  buys: { supplier: string; qty: number }[]; flags: string[]; alternates: Alternate[];
}
interface Check { vehicles: number; ready: number; cost: number; shortParts: number; unmatchedLines: number; parts: PartPlan[]; lines: Line[] }
interface Suggestion { partId: string | null; mpn: string | null; tier: string; label: string; accepted: boolean; reason: string; reply: string }
interface EvalRow { kind: string; passed: number; total: number; wrong: number }
interface Event { id: number; topic: string; payload: string }

async function gql<T>(query: string, variables: object = {}): Promise<T> {
  const res = await fetch("/graphql", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ query, variables }) });
  const body = await res.json().catch(() => null);
  if (!body) throw new Error(`Server answered ${res.status}`);
  if (body.errors) throw new Error(body.errors[0].message);
  return body.data;
}

const CHECK = `query($s: String!, $i: CheckInput!) { check(session: $s, input: $i) {
  vehicles ready cost shortParts unmatchedLines
  parts { partId mpn refs need stock short substituteMpn buys { supplier qty } flags alternates { partId mpn stock price allowed reasons } }
  lines { index ref qty text partId mpn method note candidates { partId mpn description } } } }`;

const session = sessionStorage.getItem("s") ?? crypto.randomUUID();
sessionStorage.setItem("s", session);

const METHOD: Record<string, string> = {
  "part-number": "part number", "supplier-sku": "supplier code", "packaging-suffix": "pack suffix", description: "description", none: "needs a person",
};

const theme = createTheme({ palette: { primary: { main: "#0b6b53" }, background: { default: "#f5f6f4" } } });

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Card variant="outlined">
      <CardContent>
        <Typography variant="h6" component="h2" gutterBottom>{title}</Typography>
        {children}
      </CardContent>
    </Card>
  );
}

function App() {
  const [orders, setOrders] = useState("");
  const [vehicles, setVehicles] = useState("40");
  const [days, setDays] = useState("5");
  const [confirmed, setConfirmed] = useState<{ line: number; partId: string }[]>([]);
  const [result, setResult] = useState<Check | null>(null);
  const [suggestions, setSuggestions] = useState<Record<number, Suggestion | "busy">>({});
  const [events, setEvents] = useState<Event[]>([]);
  const [evalRows, setEval] = useState<EvalRow[]>([]);
  const [error, setError] = useState("");

  const guard = (work: () => Promise<void>) => work().then(() => undefined, (e: Error) => setError(e.message));

  async function check(text = orders, picks = confirmed) {
    setError("");
    const d = await gql<{ check: Check }>(CHECK, { s: session, i: { orders: text, vehicles: Number(vehicles), needByDays: Number(days), confirmed: picks } });
    setResult(d.check);
    const e = await gql<{ events: Event[] }>(`query($s: String!) { events(session: $s) { id topic payload } }`, { s: session });
    setEvents(e.events);
  }

  useEffect(() => {
    void guard(async () => {
      const d = await gql<{ sampleOrders: string; eval: EvalRow[] }>(`{ sampleOrders eval { kind passed total wrong } }`);
      setOrders(d.sampleOrders);
      setEval(d.eval);
      await check(d.sampleOrders);
    });
  }, []);

  const approve = (partId: string, substituteId: string) => guard(async () => {
    setError("");
    await gql(`mutation($s: String!, $p: ID!, $a: ID!) { approveSubstitute(session: $s, partId: $p, substituteId: $a, approvedBy: "demo parts lead") }`,
      { s: session, p: partId, a: substituteId });
    await check();
  });

  const ask = (line: Line) => guard(async () => {
    setSuggestions((s) => ({ ...s, [line.index]: "busy" }));
    const d = await gql<{ suggestMatch: Suggestion }>(
      `mutation($s: String!, $t: String!) { suggestMatch(session: $s, text: $t) { partId mpn tier label accepted reason reply } }`,
      { s: session, t: line.text });
    setSuggestions((s) => ({ ...s, [line.index]: d.suggestMatch }));
  });

  const confirm = (line: number, partId: string) => guard(async () => {
    const picks = [...confirmed.filter((c) => c.line !== line), { line, partId }];
    setConfirmed(picks);
    await check(orders, picks);
  });

  const startOver = () => guard(async () => {
    await gql(`mutation($s: String!) { reset(session: $s) }`, { s: session });
    setConfirmed([]);
    setSuggestions({});
    await check(orders, []);
  });

  const open = result?.lines.filter((l) => !l.partId) ?? [];
  const short = result?.parts.filter((p) => p.short || p.substituteMpn) ?? [];

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Container maxWidth="lg" sx={{ py: 3 }}>
        <Stack spacing={2}>
          <Box>
            <Typography variant="h4" component="h1">Repair parts shortage desk</Typography>
            <Typography color="text.secondary">
              Paste the parts list for a queue of fleet repair orders as technicians actually type it. Each line is matched to a catalog part,
              stock is added up across suppliers, and you see how many vehicles can go back on the road today, what holds the rest, and which
              substitutes are safe. All parts, suppliers and vehicles are invented.
            </Typography>
          </Box>

          {error && <Alert severity="error" onClose={() => setError("")} data-testid="error">{error}</Alert>}

          <Section title="1. Repair order parts list">
            <TextField multiline fullWidth minRows={6} value={orders} onChange={(e) => { setOrders(e.target.value); setConfirmed([]); setSuggestions({}); }}
              inputProps={{ "aria-label": "repair order parts list", style: { fontFamily: "monospace", fontSize: 13 } }} />
            <Stack direction="row" spacing={2} sx={{ mt: 2 }} flexWrap="wrap" useFlexGap>
              <TextField size="small" label="Vehicles in the queue" type="number" value={vehicles} onChange={(e) => setVehicles(e.target.value)} />
              <TextField size="small" label="Parts needed in (days)" type="number" value={days} onChange={(e) => setDays(e.target.value)} />
              <Button variant="contained" onClick={() => guard(() => check())}>Check parts</Button>
              <Button onClick={startOver}>Start over</Button>
            </Stack>
          </Section>

          {result && (
            <Alert severity={result.shortParts || result.unmatchedLines ? "warning" : "success"} data-testid="summary">
              <strong>{result.ready} of {result.vehicles} vehicles</strong> can be completed from stock today.{" "}
              {result.shortParts} part{result.shortParts === 1 ? "" : "s"} short · {result.unmatchedLines} line{result.unmatchedLines === 1 ? "" : "s"} not
              yet matched (not counted) · parts cost ${result.cost.toLocaleString("en-US", { minimumFractionDigits: 2 })}
            </Alert>
          )}

          {open.length > 0 && (
            <Section title="2. Lines the rules will not guess">
              <Stack spacing={2}>
                {open.map((l) => {
                  const s = suggestions[l.index];
                  return (
                    <Box key={l.index} data-testid={`open-${l.ref}`}>
                      <Typography><strong>{l.ref}</strong> “{l.text}” · {l.note}</Typography>
                      <Stack direction="row" spacing={1} sx={{ mt: 1 }} flexWrap="wrap" useFlexGap>
                        {l.candidates.map((c) => (
                          <Button key={c.partId} size="small" variant="outlined" onClick={() => confirm(l.index, c.partId)} title={c.description}>
                            Use {c.mpn} ({c.description})
                          </Button>
                        ))}
                        {l.candidates.length > 0 && (
                          <Button size="small" variant="contained" disabled={s === "busy"} onClick={() => ask(l)}>
                            {s === "busy" ? "Asking the model…" : "Ask the model"}
                          </Button>
                        )}
                      </Stack>
                      {s && s !== "busy" && (
                        <Alert severity={s.accepted ? "info" : "warning"} sx={{ mt: 1 }} data-testid="suggestion"
                          action={s.accepted && s.partId ? <Button onClick={() => confirm(l.index, s.partId!)}>Confirm</Button> : undefined}>
                          {s.accepted ? `Model suggests ${s.mpn}. ` : ""}{s.reason}
                          {s.tier !== "none" && <Typography variant="caption" display="block">Answered by: {s.label || s.tier}</Typography>}
                        </Alert>
                      )}
                    </Box>
                  );
                })}
              </Stack>
            </Section>
          )}

          {short.length > 0 && (
            <Section title="3. What holds vehicles in the shop">
              <Stack spacing={3}>
                {short.map((p) => (
                  <Box key={p.partId} data-testid={`short-${p.mpn}`}>
                    <Typography>
                      <strong>{p.mpn}</strong> ({p.refs.join(", ")}): need {p.need}, in stock {p.stock}{" "}
                      {p.short ? <Chip size="small" color="error" label={`short ${p.short}`} /> : <Chip size="small" color="success" label={`covered by ${p.substituteMpn}`} />}
                    </Typography>
                    <Typography variant="body2" color="text.secondary">{p.flags.join(" · ")}</Typography>
                    {p.short > 0 && (
                      <TableContainer>
                        <Table size="small">
                          <TableBody>
                            {p.alternates.map((a) => (
                              <TableRow key={a.partId}>
                                <TableCell sx={{ width: 190 }}>{a.mpn}</TableCell>
                                <TableCell sx={{ width: 130, whiteSpace: "nowrap" }}>{a.stock} in stock</TableCell>
                                <TableCell>{a.allowed ? "Drop-in: same fit, grade and rating" : `Blocked: ${a.reasons.join("; ")}`}</TableCell>
                                <TableCell align="right" sx={{ width: 150 }}>
                                  <Button size="small" variant={a.allowed ? "contained" : "text"} color={a.allowed ? "primary" : "inherit"}
                                    onClick={() => approve(p.partId, a.partId)} data-testid={a.allowed ? "approve" : "try-blocked"}>
                                    {a.allowed ? "Approve" : "Try anyway"}
                                  </Button>
                                </TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </TableContainer>
                    )}
                  </Box>
                ))}
              </Stack>
            </Section>
          )}

          {result && (
            <Section title="4. Every line, and how it was matched">
              <TableContainer>
                <Table size="small">
                  <TableHead>
                    <TableRow><TableCell>Order</TableCell><TableCell>Qty</TableCell><TableCell>As written</TableCell><TableCell>Matched part</TableCell><TableCell>How</TableCell></TableRow>
                  </TableHead>
                  <TableBody>
                    {result.lines.map((l) => (
                      <TableRow key={l.index}>
                        <TableCell>{l.ref}</TableCell><TableCell>{l.qty}</TableCell><TableCell>{l.text}</TableCell>
                        <TableCell>{l.mpn ?? "—"}</TableCell>
                        <TableCell><Chip size="small" color={l.partId ? "default" : "warning"} label={l.note.startsWith("Confirmed") ? "parts lead confirmed" : METHOD[l.method]} /></TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            </Section>
          )}

          {events.length > 0 && (
            <Section title="Approval events">
              <Typography variant="body2" color="text.secondary">Written to a Postgres outbox in the same transaction as the approval, ready for a message queue.</Typography>
              {events.map((e) => <Typography key={e.id} variant="body2" sx={{ fontFamily: "monospace", mt: 1, wordBreak: "break-word" }} data-testid="event">{e.topic} {e.payload}</Typography>)}
            </Section>
          )}

          {evalRows.length > 0 && (
            <Section title="How often the matching rules are right">
              <Table size="small" data-testid="eval">
                <TableHead><TableRow><TableCell>Kind of line</TableCell><TableCell>Handled correctly</TableCell><TableCell>Wrong part chosen</TableCell></TableRow></TableHead>
                <TableBody>
                  {evalRows.map((r) => <TableRow key={r.kind}><TableCell>{r.kind}</TableCell><TableCell>{r.passed} / {r.total}</TableCell><TableCell>{r.wrong}</TableCell></TableRow>)}
                </TableBody>
              </Table>
              <Typography variant="caption">Rules only, on a small hand-labelled set; the model is not scored here.</Typography>
            </Section>
          )}

          <Typography variant="body2" color="text.secondary">
            React, NestJS, GraphQL and PostgreSQL.{" "}
            <Link href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/repair-parts-shortage-desk">Code and technical details</Link>
          </Typography>
        </Stack>
      </Container>
    </ThemeProvider>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
