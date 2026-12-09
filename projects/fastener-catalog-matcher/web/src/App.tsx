import { AppBar, Box, Chip, Container, Tab, Tabs, Toolbar, Typography } from "@mui/material";
import { useAtom, useAtomValue, useSetAtom } from "jotai";
import { useEffect } from "react";
import { api } from "./api";
import AuditPanel from "./AuditPanel";
import EvalPanel from "./EvalPanel";
import MatchPanel from "./MatchPanel";
import { analysisAtom, configAtom, errorAtom, providerAtom, sidAtom, tabAtom, textAtom } from "./state";

export default function App() {
  const [tab, setTab] = useAtom(tabAtom);
  const [config, setConfig] = useAtom(configAtom);
  const sid = useAtomValue(sidAtom);
  const setText = useSetAtom(textAtom);
  const setAnalysis = useSetAtom(analysisAtom);
  const setProvider = useSetAtom(providerAtom);
  const setError = useSetAtom(errorAtom);

  useEffect(() => {
    api.config().then(async (c) => {
      setConfig(c);
      const text = c.scenarios.ambiguous.text;
      setText(text);
      if (c.llm_available) setProvider("llm");
      setAnalysis(await api.analyze(sid, text, "offline", false));
    }).catch((e) => setError(String(e.message ?? e)));
  }, []);

  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "#f4f6f8" }}>
      <AppBar position="static" color="primary" elevation={0}>
        <Toolbar variant="dense" sx={{ gap: 2 }}>
          <Typography variant="h6" sx={{ fontSize: 17 }}>Fastener catalog matcher</Typography>
          <Typography variant="body2" sx={{ opacity: 0.85, flex: 1 }}>
            Code parses and prices. The model only resolves what is ambiguous. Every claim is checked.
          </Typography>
          <Chip size="small" label={config?.llm_available ? "free LLM gateway on" : "offline only"} sx={{ bgcolor: "#ffffff22", color: "#fff" }} />
        </Toolbar>
        <Tabs value={tab} onChange={(_, v) => setTab(v)} textColor="inherit" indicatorColor="secondary">
          <Tab value="match" label="Match an RFQ" data-testid="tab-match" />
          <Tab value="eval" label="Eval" data-testid="tab-eval" />
          <Tab value="audit" label="Audit log" data-testid="tab-audit" />
        </Tabs>
      </AppBar>
      <Container maxWidth="xl" sx={{ py: 2 }}>
        {tab === "match" && <MatchPanel />}
        {tab === "eval" && <EvalPanel />}
        {tab === "audit" && <AuditPanel />}
      </Container>
      <Typography className="free-model-note" variant="body2" sx={{ fontSize: 12, color: "text.secondary", textAlign: "center", px: 2, pb: 3 }}>
        AI answers in this demo are backed by limited free models: a free hosted tier first, then a small CPU model on a shared demo server. When they are busy, the page shows its built-in answer instead.
      </Typography>
    </Box>
  );
}
