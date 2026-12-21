import { useEffect, useState } from "react";
import Alert from "@mui/material/Alert";
import Card from "@mui/material/Card";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

import { api } from "../api";
import type { StandardsResult } from "../types";

export default function StandardsScreen() {
  const [data, setData] = useState<StandardsResult | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .standards()
      .then(setData)
      .catch((exc) => setError(exc instanceof Error ? exc.message : String(exc)));
  }, []);

  return (
    <Stack spacing={2}>
      <Card>
        <CardContent>
          <Typography variant="h2" gutterBottom>
            5. Technical standards and release checks
          </Typography>
          <Typography variant="body2" color="text.secondary" gutterBottom>
            These rows come from the running service: the image build ran lint and the test suite, and the API checks
            the database, migrations, contract routes and the user it runs as.
          </Typography>
          {error && <Alert severity="error">{error}</Alert>}
          {data && (
            <table className="plain-table" data-testid="standards-checks">
              <thead>
                <tr>
                  <th>Check</th>
                  <th>Status</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>
                {data.checks.map((check) => (
                  <tr key={check.name}>
                    <td>{check.name}</td>
                    <td>
                      <Chip size="small" label={check.status} color={check.status === "pass" ? "success" : "warning"} />
                    </td>
                    <td>{check.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      {data && (
        <Card>
          <CardContent>
            <Typography variant="h2" gutterBottom>
              Build and review standards
            </Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap" sx={{ mb: 1.5 }}>
              <Chip size="small" label={`Python ${data.build.python}`} />
              <Chip size="small" label={`Django ${data.build.django}`} />
              <Chip size="small" label={`API contract ${data.api_version}`} />
              {data.build.tests_passed !== null && <Chip size="small" label={`${data.build.tests_passed} tests passed at build`} />}
              <Chip size="small" label={`ruff: ${data.build.ruff}`} />
              {data.build.built_at && <Chip size="small" variant="outlined" label={`built ${data.build.built_at}`} />}
            </Stack>
            <Typography variant="body2" color="text.secondary">
              Code review checklist and technical standards: <span className="mono">{data.docs.standards}</span>. Why two
              services share one container: <span className="mono">{data.docs.adr}</span>. The repository README carries
              the run steps, tests and the API list.
            </Typography>
          </CardContent>
        </Card>
      )}
    </Stack>
  );
}
