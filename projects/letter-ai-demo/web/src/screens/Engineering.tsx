import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import Accordion from "@mui/material/Accordion";
import AccordionDetails from "@mui/material/AccordionDetails";
import AccordionSummary from "@mui/material/AccordionSummary";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import LinearProgress from "@mui/material/LinearProgress";
import Stack from "@mui/material/Stack";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import Typography from "@mui/material/Typography";
import Grid from "@mui/material/Grid2";
import { useEffect, useState, type ReactNode } from "react";
import { useCacheHit } from "../components/hooks";
import { kb } from "../format";
import { useAppDispatch, useAppSelector } from "../store";
import { useBuildInfoQuery } from "../store/api";
import { walk } from "../store/slices";
import { rate, subscribeVitals, type Vitals } from "../vitals";

function Panel({ title, children, id }: { title: string; children: ReactNode; id: string }) {
  return (
    <Card component="section" aria-labelledby={id}>
      <CardContent>
        <Typography id={id} variant="h6" component="h2" sx={{ mb: 1.5 }}>
          {title}
        </Typography>
        {children}
      </CardContent>
    </Card>
  );
}

function Stat({ label, value, sub, testid }: { label: string; value: ReactNode; sub?: string; testid?: string }) {
  return (
    <Box>
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      <Typography variant="h5" component="p" sx={{ lineHeight: 1.15, fontVariantNumeric: "tabular-nums" }} data-testid={testid}>
        {value}
      </Typography>
      {sub && (
        <Typography variant="caption" color="text.secondary">
          {sub}
        </Typography>
      )}
    </Box>
  );
}

function VitalsPanel() {
  const [v, setV] = useState<Vitals | null>(null);
  useEffect(() => subscribeVitals(setV), []);
  const row = (name: string, key: "lcp" | "cls" | "inp", unit: string, val: number | null, supported: boolean, hint: string) => {
    const r = val == null ? null : rate(key, val);
    return (
      <Stack direction="row" alignItems="center" spacing={1} key={key} data-vital={key}>
        <Box sx={{ flex: 1 }}>
          <Typography variant="body2" sx={{ fontWeight: 650 }}>
            {name}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {hint}
          </Typography>
        </Box>
        <Typography sx={{ fontVariantNumeric: "tabular-nums", fontWeight: 700 }}>{!supported ? "n/a" : val == null ? "waiting" : key === "cls" ? val.toFixed(3) : `${Math.round(val)}${unit}`}</Typography>
        {r && <Chip size="small" color={r === "good" ? "success" : r === "poor" ? "error" : "warning"} variant="outlined" label={r} />}
      </Stack>
    );
  };
  return (
    <Stack spacing={1.5}>
      {row("Largest contentful paint", "lcp", " ms", v?.lcp ?? null, v?.supported.lcp ?? false, "good under 2,500 ms")}
      {row("Layout shift", "cls", "", v ? v.cls : null, v?.supported.cls ?? false, "good under 0.1")}
      {row("Slowest interaction so far", "inp", " ms", v?.inp ?? null, v?.supported.inp ?? false, "good under 200 ms. Click around, then look again")}
      <Typography variant="caption" color="text.secondary">
        Measured in your browser with PerformanceObserver, not simulated. Some browsers do not report every metric.
      </Typography>
    </Stack>
  );
}

const DECISIONS: [string, string][] = [
  ["Why RTK Query plus a small ETag layer, not hand-rolled fetch", "RTK Query gives de-duplication, cache lifetimes, tags and optimistic patches for free. The ETag layer in store/api.ts adds what it does not: conditional requests. A stale list costs a header round trip and no body. Trade-off: the cache is per tab and not persisted; a service worker would add that."],
  ["Streaming through fetch, not EventSource", "The brief and drafts need POST bodies and an abort button, which EventSource cannot do. The parser is 20 lines and unit tested. Tokens are batched to one dispatch per animation frame so a fast stream does not re-render a hundred times a second."],
  ["Optimistic stage change with a rollback", "The click feels instant, the server stays the authority. A refused move restores the exact previous cache entries and says why. Trade-off: two cache entries (list and detail) must be patched together."],
  ["Virtual list over pagination", "3,000 rows are one cached response and about a dozen DOM nodes. Search is instant and keyboard navigation works across the whole set. At 300,000 rows this would move to cursor pages."],
  ["Rules where a model would sit", "The writer, buyer and checker are deterministic so the demo is free, repeatable and testable. The interface (stream events, citations, validation before display) is the part that carries over to a model."],
  ["Accessibility as a test, not a promise", "Every screen has an axe check in the test run, live regions announce finished streams rather than every token, focus moves to a cited quote, and motion respects the reduced-motion setting."],
];

export default function Engineering() {
  const dispatch = useAppDispatch();
  const l = useAppSelector((s) => s.ledger);
  const rows = useAppSelector((s) => s.ui.rows);
  const b = useBuildInfoQuery();
  useCacheHit(b);
  useEffect(() => {
    dispatch(walk.actions.complete("engineering"));
  }, [dispatch]);
  const info = b.data;
  const initial = info?.chunks?.filter((c) => c.initial) ?? [];
  const lazy = info?.chunks?.filter((c) => !c.initial && c.kind === "js") ?? [];
  const sum = (xs: { gzip: number }[]) => xs.reduce((n, c) => n + c.gzip, 0);
  const saved = l.requests ? Math.round(((l.revalidated + l.cacheHits) / (l.requests + l.cacheHits)) * 100) : 0;

  return (
    <Stack spacing={2.5}>
      <Box>
        <Typography variant="h4" component="h1">
          Under the hood
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Live numbers from this session, plus what the build and the test run measured.
        </Typography>
      </Box>
      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, md: 7 }}>
          <Panel id="net-h" title="Requests and caching">
            <Grid container spacing={2} sx={{ mb: 2 }}>
              <Grid size={{ xs: 6, sm: 3 }}>
                <Stat label="Sent to server" value={l.requests} testid="stat-requests" />
              </Grid>
              <Grid size={{ xs: 6, sm: 3 }}>
                <Stat label="Not modified (304)" value={l.revalidated} testid="stat-304" sub={`${kb(l.bytesSaved)} not sent`} />
              </Grid>
              <Grid size={{ xs: 6, sm: 3 }}>
                <Stat label="Served from cache" value={l.cacheHits} testid="stat-cache" sub="no request at all" />
              </Grid>
              <Grid size={{ xs: 6, sm: 3 }}>
                <Stat label="Cancelled" value={l.aborted} testid="stat-aborted" sub={`${l.streams} streams`} />
              </Grid>
            </Grid>
            <Typography variant="body2" sx={{ mb: 1 }}>
              {saved}% of reads avoided a body or a request. {kb(l.bytesDown)} downloaded this session.
            </Typography>
            <Box sx={{ overflowX: "auto" }}>
              <Table size="small" aria-label="Last requests">
                <TableHead>
                  <TableRow>
                    <TableCell>Request</TableCell>
                    <TableCell>Result</TableCell>
                    <TableCell align="right">ms</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody data-testid="req-log">
                  {l.log.length === 0 && (
                    <TableRow>
                      <TableCell colSpan={3}>No requests yet. Open Deals, then come back.</TableCell>
                    </TableRow>
                  )}
                  {l.log.map((r) => (
                    <TableRow key={r.id}>
                      <TableCell sx={{ fontFamily: "ui-monospace, monospace", fontSize: 12, wordBreak: "break-all" }}>
                        {r.method} {r.url}
                      </TableCell>
                      <TableCell>
                        <Chip size="small" variant="outlined" color={r.kind === "revalidated" ? "success" : r.kind === "error" ? "error" : r.kind === "aborted" ? "warning" : "default"} label={r.kind === "revalidated" ? "304" : r.kind === "aborted" ? "cancelled" : String(r.status)} />
                      </TableCell>
                      <TableCell align="right">{r.ms}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Box>
          </Panel>
        </Grid>
        <Grid size={{ xs: 12, md: 5 }}>
          <Stack spacing={2.5}>
            <Panel id="vit-h" title="Web vitals, measured here">
              <VitalsPanel />
            </Panel>
            <Panel id="rows-h" title="Rendering">
              <Typography variant="body2" data-testid="rows-stat">
                {rows ? `The library list holds ${rows.total.toLocaleString("en-US")} rows and draws ${rows.rendered}.` : "Open the library and this fills in with the number of rows actually in the DOM."}
              </Typography>
            </Panel>
          </Stack>
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <Panel id="build-h" title="Bundle, from this build">
            {info?.available && info.chunks ? (
              <>
                <Typography variant="body2" sx={{ mb: 1.5 }} data-testid="initial-kb">
                  First load: <strong>{kb(sum(initial))}</strong> gzip ({initial.length} files). Screens and icons load on demand: {kb(sum(lazy))} more across {lazy.length} chunks.
                </Typography>
                <Stack spacing={1}>
                  {[...info.chunks].sort((a, c) => c.gzip - a.gzip).map((c) => (
                    <Box key={c.file}>
                      <Stack direction="row" spacing={1}>
                        <Typography variant="caption" sx={{ flex: 1, fontFamily: "ui-monospace, monospace" }} noWrap>
                          {c.file}
                        </Typography>
                        <Chip size="small" label={c.initial ? "first load" : "on demand"} color={c.initial ? "primary" : "default"} variant="outlined" sx={{ height: 18, fontSize: 10 }} />
                        <Typography variant="caption" sx={{ minWidth: 56, textAlign: "right" }}>
                          {kb(c.gzip)}
                        </Typography>
                      </Stack>
                      <LinearProgress variant="determinate" value={Math.min(100, (c.gzip / Math.max(...info.chunks!.map((x) => x.gzip))) * 100)} aria-hidden sx={{ height: 4, borderRadius: 2 }} />
                    </Box>
                  ))}
                </Stack>
              </>
            ) : (
              <Alert severity="info">Bundle sizes are written when the container image is built. This run has no build report.</Alert>
            )}
          </Panel>
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <Panel id="tests-h" title="Tests, from this build">
            {info?.tests?.available ? (
              <>
                <Stack direction="row" spacing={3} sx={{ mb: 1.5 }}>
                  <Stat label="Front-end tests" value={`${info.tests.passed}/${info.tests.total}`} sub="Vitest, Testing Library, axe" testid="stat-fe-tests" />
                  <Stat label="Back-end tests" value={info.backend_tests || "n/a"} sub="pytest" testid="stat-be-tests" />
                </Stack>
                <Table size="small" aria-label="Test files">
                  <TableBody>
                    {info.tests.files?.map((f) => (
                      <TableRow key={f.name}>
                        <TableCell sx={{ fontFamily: "ui-monospace, monospace", fontSize: 12 }}>{f.name}</TableCell>
                        <TableCell align="right">
                          {f.passed}/{f.total}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                {info.tests.a11y && info.tests.a11y.length > 0 && (
                  <Typography variant="caption" color="text.secondary" component="p" sx={{ mt: 1 }}>
                    Accessibility (axe, no violations on): {info.tests.a11y.map((a) => `${a.name}${a.ok ? "" : " FAILED"}`).join(", ")}.
                  </Typography>
                )}
              </>
            ) : (
              <Alert severity="info">Test results are recorded when the container image is built. This run has no build report.</Alert>
            )}
          </Panel>
        </Grid>
      </Grid>
      <Box component="section" aria-labelledby="dec-h">
        <Typography id="dec-h" variant="h5" component="h2" sx={{ mb: 1 }}>
          Decisions and trade-offs
        </Typography>
        {DECISIONS.map(([t, d]) => (
          <Accordion key={t} disableGutters variant="outlined" sx={{ "&:before": { display: "none" } }}>
            <AccordionSummary expandIcon={<ExpandMoreIcon />}>
              <Typography sx={{ fontWeight: 650 }}>{t}</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Typography variant="body2" color="text.secondary">
                {d}
              </Typography>
            </AccordionDetails>
          </Accordion>
        ))}
      </Box>
    </Stack>
  );
}
