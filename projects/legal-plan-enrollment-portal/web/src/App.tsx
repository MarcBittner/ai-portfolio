import { useCallback, useEffect, useState } from "react";
import AppBar from "@mui/material/AppBar";
import Alert from "@mui/material/Alert";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import CircularProgress from "@mui/material/CircularProgress";
import Stack from "@mui/material/Stack";
import Tab from "@mui/material/Tab";
import Tabs from "@mui/material/Tabs";
import Toolbar from "@mui/material/Toolbar";
import Typography from "@mui/material/Typography";

import { api } from "./api";
import EnrollmentScreen from "./screens/EnrollmentScreen";
import AssistScreen from "./screens/AssistScreen";
import IntegrationsScreen from "./screens/IntegrationsScreen";
import MatterScreen from "./screens/MatterScreen";
import MembersScreen from "./screens/MembersScreen";
import StandardsScreen from "./screens/StandardsScreen";
import type { Matter, Meta } from "./types";

const STEPS = [
  {
    title: "1. Take an enrollment election",
    text: "Priya (Riverside Health) moves from Silver to Gold while her employer's window is open. Payroll sets the premium deduction first; one transient failure is retried. Try Lena (Harbor & Pine) to see a closed window refuse.",
    tab: 0,
  },
  {
    title: "2. Check eligibility",
    text: "Pick a member and matter type. The API asks the employer HR feed and applies the plan rule in PostgreSQL. Try M-1003 Priya Raman for a waiting-period refusal.",
    tab: 1,
  },
  {
    title: "3. Open a matter",
    text: "Submit a matter with the provider directory set to one transient failure. The trace shows a 503, a retry and then attorney, document packet and billing entries.",
    tab: 2,
  },
  {
    title: "4. Replay a webhook",
    text: "Send the signed employer-feed webhook twice: the first call updates Priya's coverage start, the second is ignored as a duplicate event id.",
    tab: 3,
  },
  {
    title: "5. Standards and release gate",
    text: "Lint, tests, migrations, database engine, API contract and image user, read from the running service and the build.",
    tab: 5,
  },
];

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [matters, setMatters] = useState<Matter[]>([]);
  const [tab, setTab] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [resetting, setResetting] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [metaResponse, mattersResponse] = await Promise.all([api.meta(), api.matters()]);
      setMeta(metaResponse);
      setMatters(mattersResponse.matters);
      setError("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function reset() {
    setResetting(true);
    setNotice("");
    try {
      const response = await api.reset();
      await refresh();
      setNotice(response.message);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setResetting(false);
    }
  }

  return (
    <div className="app-shell">
      <AppBar position="static" className="top-bar">
        <Toolbar>
          <Typography variant="h1" component="h1" sx={{ flexGrow: 1 }} data-testid="app-title">
            Legal plan enrollment portal
          </Typography>
          <Button color="inherit" onClick={reset} disabled={resetting} data-testid="reset-demo">
            {resetting ? "Resetting…" : "Restore sample data"}
          </Button>
        </Toolbar>
      </AppBar>

      <main className="content">
        <Typography variant="body1" className="subtitle">
          Group legal insurance: employer open enrollment, member plan elections with payroll deductions, eligibility, matter
          intake, attorney network and billing — a React and Material UI front end over a Django REST API on PostgreSQL, with a separate integration microservice
          calling the external systems. Synthetic data.
        </Typography>

        {error && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {error}
          </Alert>
        )}
        {notice && (
          <Alert severity="info" sx={{ mt: 2 }}>
            {notice}
          </Alert>
        )}

        <Card className="walk-card" sx={{ mt: 2 }}>
          <CardContent>
            <Stack direction="row" alignItems="center" justifyContent="space-between" flexWrap="wrap" spacing={1}>
              <Typography variant="h2">Guided path (about three minutes)</Typography>
              {meta && (
                <Typography variant="body2" color="text.secondary">
                  API {meta.api_version} · connector microservice {meta.connector_ok ? "reachable" : "unreachable"}
                </Typography>
              )}
            </Stack>
            <div className="walk-steps">
              {STEPS.map((step) => (
                <div className="walk-step" key={step.title}>
                  <span className="step-title">{step.title}</span>
                  <span className="step-text">{step.text}</span>
                  <Button size="small" variant="outlined" onClick={() => setTab(step.tab)}>
                    Open
                  </Button>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Tabs value={tab} onChange={(_, value) => setTab(value)} className="tabs-row" variant="scrollable" scrollButtons="auto">
          <Tab label="Enrollment" />
          <Tab label="Members & eligibility" />
          <Tab label="Matter intake" />
          <Tab label="Integrations" />
          <Tab label="Coverage assistant" />
          <Tab label="Standards" />
        </Tabs>

        {!meta ? (
          <Stack alignItems="center" sx={{ py: 6 }}>
            <CircularProgress size={28} />
          </Stack>
        ) : (
          <>
            {tab === 0 && <EnrollmentScreen meta={meta} onChanged={() => void refresh()} />}
            {tab === 1 && <MembersScreen meta={meta} onChanged={() => void refresh()} />}
            {tab === 2 && <MatterScreen meta={meta} matters={matters} onChanged={() => void refresh()} />}
            {tab === 3 && <IntegrationsScreen meta={meta} onChanged={() => void refresh()} />}
            {tab === 4 && <AssistScreen meta={meta} />}
            {tab === 5 && <StandardsScreen />}
          </>
        )}

        <Typography variant="body2" className="footer-note">
          Independent portfolio demo with invented plans, members and attorneys. Not affiliated with any insurer, legal
          plan or employer. Read the project README for the technical details and the code-review standards.
        </Typography>
      </main>
    </div>
  );
}
