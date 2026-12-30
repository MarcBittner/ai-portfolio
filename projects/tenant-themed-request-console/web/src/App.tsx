import {
  Alert, AppBar, Box, Button, Container, CssBaseline, Stack, TextField, ThemeProvider, Toolbar, Typography,
} from "@mui/material";
import { useEffect, useMemo, useState } from "react";
import { api, type Directory, type RoleId, type ThemeTokens } from "./api";
import { BrandStudio } from "./BrandStudio";
import { buildTheme } from "./theme";
import { STEPS, Tour } from "./Tour";
import { Workspace } from "./Workspace";

const DEFAULT_THEME: ThemeTokens = {
  primary: "#0b5c8a", secondary: "#7a3e00", background: "#f4f8fb", radius: 4, font: "sans", density: "comfortable",
};

export function App() {
  const [directory, setDirectory] = useState<Directory | null>(null);
  const [failed, setFailed] = useState("");
  const [tenant, setTenant] = useState("harbor");
  const [role, setRole] = useState<RoleId>("member");
  const [view, setView] = useState<"work" | "brand">("work");
  const [step, setStep] = useState<number | null>(null);
  const [brands, setBrands] = useState<Record<string, ThemeTokens>>({});
  const [brandVersion, setBrandVersion] = useState(0);

  useEffect(() => {
    api<Directory>("tenants").then(setDirectory, (e: Error) => setFailed(e.message));
  }, []);

  const tokens = brands[tenant] ?? directory?.tenants[tenant]?.theme ?? DEFAULT_THEME;
  const theme = useMemo(() => buildTheme(tokens), [tokens]);

  function go(n: number) {
    const s = STEPS[n];
    setStep(n);
    setTenant(s.tenant);
    setRole(s.role);
    setView(s.view);
  }

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <a href="#main" className="skip">Skip to content</a>
      <style>{".skip{position:absolute;left:-999px}.skip:focus{left:8px;top:8px;z-index:2000;background:#fff;color:#000;padding:8px}"}</style>
      <AppBar position="static" elevation={0}>
        <Toolbar sx={{ gap: 1, flexWrap: "wrap", py: 1 }}>
          <Typography component="h1" variant="h1" sx={{ flexGrow: 1 }}>
            {directory?.tenants[tenant]?.name ?? "Request console"}
          </Typography>
          <Button color="inherit" variant="outlined" onClick={() => go(0)}>Start guided tour</Button>
        </Toolbar>
      </AppBar>
      <Container component="main" id="main" maxWidth="md" sx={{ py: 2 }}>
        <Stack spacing={2}>
          <Typography variant="body2">
            A demo: one front end for three made-up organisations and three audiences. The data is synthetic: all names,
            medicines and prices are invented, and switching the role stands in for signing in. Do not type real personal data.
          </Typography>
          {failed && <Alert severity="error">{failed} Reload the page.</Alert>}
          {directory && (
            <>
              <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" } }}>
                <TextField select label="Organisation" value={tenant} slotProps={{ select: { native: true } }}
                  onChange={(e) => setTenant(e.target.value)}>
                  {Object.entries(directory.tenants).map(([id, t]) => <option key={id} value={id}>{t.name}</option>)}
                </TextField>
                <TextField select label="Signed in as" value={role} slotProps={{ select: { native: true } }}
                  onChange={(e) => { setRole(e.target.value as RoleId); setView("work"); }}>
                  {Object.entries(directory.roles).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
                </TextField>
              </Box>
              {step !== null && <Tour step={step} go={go} end={() => setStep(null)} />}
              {role === "staff" && (
                <Stack direction="row" spacing={1} component="nav" aria-label="Staff pages">
                  {(["work", "brand"] as const).map((v) => (
                    <Button key={v} variant={view === v ? "contained" : "outlined"}
                      aria-current={view === v ? "page" : undefined} onClick={() => setView(v)}>
                      {v === "work" ? "Queue" : "Branding"}
                    </Button>
                  ))}
                </Stack>
              )}
              {role === "staff" && view === "brand" ? (
                <BrandStudio key={`${tenant}-${brandVersion}`} tokens={tokens}
                  apply={(t) => setBrands({ ...brands, [tenant]: t })}
                  reset={() => {
                    const { [tenant]: _, ...rest } = brands;
                    setBrands(rest);
                    setBrandVersion(brandVersion + 1);
                  }} />
              ) : (
                <Workspace key={`${tenant}-${role}`} tenant={tenant} role={role} />
              )}
            </>
          )}
        </Stack>
      </Container>
    </ThemeProvider>
  );
}
