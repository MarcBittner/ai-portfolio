import SearchIcon from "@mui/icons-material/Search";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import Divider from "@mui/material/Divider";
import InputAdornment from "@mui/material/InputAdornment";
import LinearProgress from "@mui/material/LinearProgress";
import MenuItem from "@mui/material/MenuItem";
import Skeleton from "@mui/material/Skeleton";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import Grid from "@mui/material/Grid2";
import { useVirtualizer } from "@tanstack/react-virtual";
import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import DraftPanel from "../components/DraftPanel";
import { useCacheHit } from "../components/hooks";
import { useAppDispatch } from "../store";
import { useAssetQuery, useLibraryQuery } from "../store/api";
import { ui } from "../store/slices";
import type { AssetRow } from "../types";

const TYPES = ["Battlecard", "One-pager", "Case study", "Deck", "Email template", "Playbook"];
const STATUSES = ["Approved", "Draft", "Needs review"];
const ROW = 68;

export function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

function AssetDetail({ id }: { id: string }) {
  const q = useAssetQuery(id);
  const a = q.data;
  if (!a) return <Skeleton variant="rounded" height={180} />;
  return (
    <Box>
      <Typography variant="h6" component="h2" data-testid="asset-title">
        {a.title}
      </Typography>
      <Stack direction="row" spacing={0.75} sx={{ my: 1 }} flexWrap="wrap" useFlexGap>
        <Chip size="small" label={a.type} />
        <Chip size="small" variant="outlined" label={a.product} />
        <Chip size="small" variant="outlined" color={a.status === "Approved" ? "success" : a.status === "Draft" ? "default" : "warning"} label={a.status} />
      </Stack>
      <Typography variant="caption" color="text.secondary" component="p">
        Owner {a.owner} · updated {a.updated_days} days ago
      </Typography>
      <Typography variant="subtitle2" sx={{ mt: 1.5 }}>
        Facts in this asset
      </Typography>
      <Box component="ul" sx={{ m: 0, pl: 2.25 }}>
        {a.facts.map((f) => (
          <li key={f}>
            <Typography variant="body2">{f}</Typography>
          </li>
        ))}
      </Box>
      {a.status === "Needs review" && (
        <Alert severity="warning" sx={{ mt: 1.5 }}>
          This asset is over a year old. Check it before it goes to a buyer.
        </Alert>
      )}
      <Divider sx={{ mt: 2 }} />
      <DraftPanel assetId={a.id} />
    </Box>
  );
}

export default function Library() {
  const [sp, setSp] = useSearchParams();
  const dispatch = useAppDispatch();
  const [text, setText] = useState(sp.get("q") ?? "");
  const type = sp.get("type") ?? "";
  const status = sp.get("status") ?? "";
  const sel = sp.get("a") ?? "";
  const q = useDebounced(text, 250);
  const res = useLibraryQuery({ q, type, status });
  useCacheHit(res);
  const items: AssetRow[] = res.data?.items ?? [];
  const parent = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);
  const v = useVirtualizer({ count: items.length, getScrollElement: () => parent.current, estimateSize: () => ROW, overscan: 6, initialRect: { width: 420, height: 560 } });
  const rendered = v.getVirtualItems().length;

  const patch = useCallback(
    (k: string, val: string) => {
      setSp(
        (p) => {
          const n = new URLSearchParams(p);
          if (val) n.set(k, val);
          else n.delete(k);
          return n;
        },
        { replace: true },
      );
    },
    [setSp],
  );

  useEffect(() => {
    if (q !== (sp.get("q") ?? "")) patch("q", q);
  }, [q, sp, patch]);
  useEffect(() => {
    setActive(0);
    parent.current?.scrollTo?.({ top: 0 });
  }, [q, type, status]);
  const total = res.data?.total ?? 0;
  useEffect(() => {
    if (total) dispatch(ui.actions.setRows({ rendered, total }));
  }, [rendered, total, dispatch]);

  const choose = (i: number) => {
    setActive(i);
    if (items[i]) patch("a", items[i].id);
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (!items.length) return;
    let n = active;
    if (e.key === "ArrowDown") n = Math.min(items.length - 1, active + 1);
    else if (e.key === "ArrowUp") n = Math.max(0, active - 1);
    else if (e.key === "Home") n = 0;
    else if (e.key === "End") n = items.length - 1;
    else if (e.key === "PageDown") n = Math.min(items.length - 1, active + 8);
    else if (e.key === "PageUp") n = Math.max(0, active - 8);
    else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      choose(active);
      return;
    } else return;
    e.preventDefault();
    setActive(n);
    v.scrollToIndex(n);
  };

  return (
    <Stack spacing={2}>
      <Box>
        <Typography variant="h4" component="h1">
          Content library
        </Typography>
        <Typography variant="body2" color="text.secondary">
          3,000 synthetic assets. Search and filters run on the server and are cached; the list only draws the rows you can see.
        </Typography>
      </Box>
      <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5}>
        <TextField
          size="small"
          label="Search assets"
          value={text}
          onChange={(e) => setText(e.target.value)}
          sx={{ flex: 1 }}
          inputProps={{ "data-testid": "lib-search" }}
          slotProps={{ input: { startAdornment: <InputAdornment position="start"><SearchIcon fontSize="small" /></InputAdornment> } }}
        />
        <TextField select size="small" label="Type" value={type} onChange={(e) => patch("type", e.target.value)} sx={{ minWidth: 160 }} inputProps={{ "data-testid": "lib-type" }}>
          <MenuItem value="">All types</MenuItem>
          {TYPES.map((t) => (
            <MenuItem key={t} value={t}>
              {t}
            </MenuItem>
          ))}
        </TextField>
        <TextField select size="small" label="Status" value={status} onChange={(e) => patch("status", e.target.value)} sx={{ minWidth: 160 }}>
          <MenuItem value="">Any status</MenuItem>
          {STATUSES.map((t) => (
            <MenuItem key={t} value={t}>
              {t}
            </MenuItem>
          ))}
        </TextField>
      </Stack>
      <Typography variant="caption" color="text.secondary" aria-live="polite" data-testid="lib-count">
        {res.data ? `${res.data.total.toLocaleString("en-US")} assets · drawing ${rendered} rows` : "Loading…"}
      </Typography>
      {res.isError && <Alert severity="error">Could not load the library. {(res.error as { message?: string })?.message}</Alert>}

      <Grid container spacing={2.5}>
        <Grid size={{ xs: 12, md: 5 }}>
          <Card sx={{ position: "relative" }}>
            {res.isFetching && <LinearProgress sx={{ position: "absolute", left: 0, right: 0, top: 0, zIndex: 1 }} aria-label="Updating results" />}
            <Box
              ref={parent}
              role="listbox"
              aria-label="Assets"
              aria-activedescendant={items[active] && v.getVirtualItems().some((x) => x.index === active) ? `asset-${items[active].id}` : undefined}
              tabIndex={0}
              onKeyDown={onKey}
              data-testid="lib-list"
              sx={{ height: { xs: 320, md: 560 }, overflow: "auto", outlineOffset: -3 }}
            >
              {res.isLoading && <Skeleton variant="rounded" height={ROW * 5} sx={{ m: 1 }} />}
              {!res.isLoading && items.length === 0 && (
                <Typography sx={{ p: 3 }} color="text.secondary">
                  Nothing matches. Try fewer words or clear a filter.
                </Typography>
              )}
              <Box sx={{ height: v.getTotalSize(), position: "relative" }}>
                {v.getVirtualItems().map((vi) => {
                  const a = items[vi.index];
                  const on = a.id === sel;
                  return (
                    <Box
                      key={a.id}
                      id={`asset-${a.id}`}
                      role="option"
                      aria-selected={on}
                      data-asset={a.id}
                      onClick={() => choose(vi.index)}
                      sx={{
                        position: "absolute",
                        top: 0,
                        left: 0,
                        right: 0,
                        height: ROW,
                        transform: `translateY(${vi.start}px)`,
                        px: 1.75,
                        py: 1,
                        borderBottom: 1,
                        borderColor: "divider",
                        cursor: "pointer",
                        bgcolor: on ? "action.selected" : vi.index === active ? "action.hover" : "transparent",
                        boxShadow: vi.index === active ? (t) => `inset 3px 0 0 ${t.palette.primary.main}` : "none",
                      }}
                    >
                      <Typography variant="body2" noWrap sx={{ fontWeight: 650 }}>
                        {a.title}
                      </Typography>
                      <Stack direction="row" spacing={0.75} alignItems="center" sx={{ mt: 0.5 }}>
                        <Chip size="small" label={a.type} sx={{ height: 20, fontSize: 11 }} />
                        <Typography variant="caption" color="text.secondary" noWrap sx={{ flex: 1 }}>
                          {a.product}
                        </Typography>
                        {a.status !== "Approved" && <Chip size="small" variant="outlined" color={a.status === "Draft" ? "default" : "warning"} label={a.status} sx={{ height: 20, fontSize: 11 }} />}
                      </Stack>
                    </Box>
                  );
                })}
              </Box>
            </Box>
          </Card>
        </Grid>
        <Grid size={{ xs: 12, md: 7 }}>
          <Card>
            <CardContent>
              {sel ? (
                <AssetDetail key={sel} id={sel} />
              ) : (
                <Typography color="text.secondary">Choose an asset to read its facts and draft an email for a deal. Arrow keys move through the list; Enter opens one.</Typography>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Stack>
  );
}
