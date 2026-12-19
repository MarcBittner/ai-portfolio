import RefreshIcon from "@mui/icons-material/Refresh";
import SearchIcon from "@mui/icons-material/Search";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import IconButton from "@mui/material/IconButton";
import InputAdornment from "@mui/material/InputAdornment";
import Skeleton from "@mui/material/Skeleton";
import Stack from "@mui/material/Stack";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import TableSortLabel from "@mui/material/TableSortLabel";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import Grid from "@mui/material/Grid2";
import { useMemo, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import HealthPill from "../components/HealthPill";
import { useCacheHit } from "../components/hooks";
import SyncChip from "../components/SyncChip";
import { money, shortDate } from "../format";
import { useDealsQuery } from "../store/api";
import type { DealRow } from "../types";

type SortKey = "score" | "amount_k" | "close_date" | "account";
const FILTERS = ["All", "At risk", "Watch", "Healthy"] as const;

export function sortDeals(rows: DealRow[], key: SortKey, dir: "asc" | "desc"): DealRow[] {
  const m = dir === "asc" ? 1 : -1;
  return [...rows].sort((a, b) => {
    const x = a[key];
    const y = b[key];
    return (x < y ? -1 : x > y ? 1 : 0) * m || a.id.localeCompare(b.id);
  });
}

export default function Deals() {
  const q = useDealsQuery();
  useCacheHit(q);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("All");
  const [text, setText] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: "asc" | "desc" }>({ key: "score", dir: "asc" });
  const rows = useMemo(() => {
    const items = q.data?.items ?? [];
    const t = text.trim().toLowerCase();
    return sortDeals(
      items.filter((d) => (filter === "All" || d.label === filter) && (!t || `${d.account} ${d.industry} ${d.stage}`.toLowerCase().includes(t))),
      sort.key,
      sort.dir,
    );
  }, [q.data, filter, text, sort]);
  const all = q.data?.items ?? [];
  const pipeline = all.reduce((n, d) => n + d.amount_k, 0);
  const atRisk = all.filter((d) => d.label === "At risk");
  const atRiskK = atRisk.reduce((n, d) => n + d.amount_k, 0);
  const avg = all.length ? Math.round(all.reduce((n, d) => n + d.score, 0) / all.length) : 0;

  const head = (key: SortKey, label: string, sx?: object) => (
    <TableCell sortDirection={sort.key === key ? sort.dir : false} sx={sx}>
      <TableSortLabel active={sort.key === key} direction={sort.key === key ? sort.dir : "asc"} onClick={() => setSort({ key, dir: sort.key === key && sort.dir === "asc" ? "desc" : "asc" })}>
        {label}
      </TableSortLabel>
    </TableCell>
  );

  return (
    <Stack spacing={2.5}>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1} alignItems={{ sm: "center" }}>
        <Box sx={{ flex: 1 }}>
          <Typography variant="h4" component="h1">
            Deals
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Health is scored from what buyers said and who has been in the room. As of Dec 18 (synthetic).
          </Typography>
        </Box>
        <Stack direction="row" spacing={1} alignItems="center">
          <SyncChip url="/api/deals" fetching={q.isFetching} />
          <IconButton aria-label="Check for changes now" onClick={() => q.refetch()} size="small" data-testid="refresh">
            <RefreshIcon />
          </IconButton>
        </Stack>
      </Stack>

      {q.isError && (
        <Alert severity="error" action={<Button color="inherit" size="small" onClick={() => q.refetch()}>Try again</Button>}>
          Could not load the deals. {(q.error as { message?: string })?.message}
        </Alert>
      )}

      <Grid container spacing={1.5} aria-label="Pipeline summary">
        {[
          ["Open pipeline", all.length ? `$${(pipeline / 1000).toFixed(2)}M` : null, `${all.length} deals`],
          ["At risk", all.length ? `$${atRiskK}k` : null, `${atRisk.length} deals under 50`],
          ["Average health", all.length ? `${avg}` : null, "out of 100"],
        ].map(([label, value, sub]) => (
          <Grid key={label} size={{ xs: 12, sm: 4 }}>
            <Card>
              <CardContent sx={{ py: 1.5, "&:last-child": { pb: 1.5 } }}>
                <Typography variant="caption" color="text.secondary">
                  {label}
                </Typography>
                <Typography variant="h5" component="p" sx={{ lineHeight: 1.2 }}>
                  {value ?? <Skeleton width={90} />}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {sub}
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        ))}
      </Grid>

      <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} alignItems={{ sm: "center" }}>
        <Stack direction="row" spacing={1} role="group" aria-label="Filter by health" sx={{ flexWrap: "wrap", rowGap: 1 }}>
          {FILTERS.map((f) => (
            <Chip key={f} label={f} clickable color={filter === f ? "primary" : "default"} variant={filter === f ? "filled" : "outlined"} onClick={() => setFilter(f)} aria-pressed={filter === f} data-filter={f} />
          ))}
        </Stack>
        <TextField
          size="small"
          label="Search deals"
          value={text}
          onChange={(e) => setText(e.target.value)}
          sx={{ ml: { sm: "auto" }, minWidth: { sm: 260 } }}
          slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> } }}
        />
      </Stack>

      <TableContainer component={Card}>
        <Table size="medium" aria-label="Deals" data-testid="deals-table">
          <TableHead>
            <TableRow>
              {head("account", "Account")}
              <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>Stage</TableCell>
              {head("amount_k", "Amount", { display: { xs: "none", sm: "table-cell" } })}
              {head("score", "Health")}
              {head("close_date", "Close", { display: { xs: "none", md: "table-cell" } })}
              <TableCell sx={{ display: { xs: "none", md: "table-cell" } }}>Biggest risk</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {q.isLoading &&
              Array.from({ length: 6 }, (_, i) => (
                <TableRow key={i}>
                  <TableCell colSpan={6}>
                    <Skeleton height={28} />
                  </TableCell>
                </TableRow>
              ))}
            {rows.map((d) => (
              <TableRow key={d.id} hover data-deal={d.id}>
                <TableCell>
                  <Typography component={RouterLink} to={`/deals/${d.id}`} sx={{ fontWeight: 700, color: "primary.main", textDecoration: "none", "&:hover": { textDecoration: "underline" } }}>
                    {d.account}
                  </Typography>
                  <Typography variant="caption" color="text.secondary" component="div">
                    {d.industry}
                    {d.locked ? " · legal review" : ""}
                  </Typography>
                </TableCell>
                <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>{d.stage}</TableCell>
                <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>{money(d.amount_k)}</TableCell>
                <TableCell>
                  <HealthPill score={d.score} label={d.label} />
                </TableCell>
                <TableCell sx={{ display: { xs: "none", md: "table-cell" } }}>{shortDate(d.close_date)}</TableCell>
                <TableCell sx={{ display: { xs: "none", md: "table-cell" }, color: "text.secondary" }}>{d.top_risk ?? "None found"}</TableCell>
              </TableRow>
            ))}
            {!q.isLoading && rows.length === 0 && (
              <TableRow>
                <TableCell colSpan={6} align="center" sx={{ py: 4 }}>
                  No deals match. <Button onClick={() => { setFilter("All"); setText(""); }}>Clear filters</Button>
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </TableContainer>
    </Stack>
  );
}
