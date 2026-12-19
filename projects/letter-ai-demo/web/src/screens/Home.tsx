import ArrowForwardIcon from "@mui/icons-material/ArrowForward";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import Card from "@mui/material/Card";
import CardActionArea from "@mui/material/CardActionArea";
import CardContent from "@mui/material/CardContent";
import Chip from "@mui/material/Chip";
import Stack from "@mui/material/Stack";
import Table from "@mui/material/Table";
import TableBody from "@mui/material/TableBody";
import TableCell from "@mui/material/TableCell";
import TableContainer from "@mui/material/TableContainer";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import Typography from "@mui/material/Typography";
import Grid from "@mui/material/Grid2";
import { Link as RouterLink } from "react-router-dom";
import { AFFILIATION } from "../format";
import { useAppDispatch } from "../store";
import { ui } from "../store/slices";

const SPACES = [
  { to: "/deals", tab: "deals", title: "Deal coaching", text: "Ten synthetic deals scored from call quotes and contacts. Prepare a meeting brief that streams in with a source behind every claim." },
  { to: "/practice", tab: "practice", title: "Practice calls", text: "Talk to a sceptical CFO, a security lead or a quiet champion. The buyer's mood moves with what you say and a scorecard updates after each turn." },
  { to: "/library", tab: "library", title: "Content library", text: "3,000 assets searched and filtered instantly in a virtual list. Draft an email for a deal and see every sentence checked against its source." },
];

const FIT: [string, string][] = [
  ["React, Redux, TypeScript", "React 18, Redux Toolkit with RTK Query and a listener middleware, strict TypeScript. State shape: API cache, streaming drafts, a request ledger, guided-walk progress."],
  ["Material UI", "Material UI v6 with one theme in light and dark, responsive layouts from phone to desktop, keyboard and screen-reader behaviour checked."],
  ["Integrating with backend APIs, caching to improve performance", "Every GET is cached in the browser and revalidated with an ETag, so a repeat visit sends no body (304). Under the hood shows the numbers live."],
  ["Automated UI testing", "Vitest and Testing Library component tests, axe accessibility checks on every screen, backend tests in pytest, and a Playwright walk of the live site."],
  ["Generative AI interfaces", "Streamed answers with a stop button, citations a reader can click, and a validator that removes claims with no source before they reach the screen."],
  ["Own the frontend: quality, scalability, maintainability", "Route-level code splitting, a virtualised list, typed API layer, decisions written down in the README."],
];

export default function Home() {
  const dispatch = useAppDispatch();
  return (
    <Stack spacing={4}>
      <Box>
        <Chip size="small" color="primary" label="Portfolio demo for Letter AI, Founding Engineer, Frontend" sx={{ mb: 2 }} />
        <Typography variant="h3" component="h1" sx={{ fontSize: { xs: 30, md: 44 }, maxWidth: 820 }}>
          A seller workspace where the front end is the product.
        </Typography>
        <Typography variant="h6" component="p" color="text.secondary" sx={{ fontWeight: 400, mt: 2, maxWidth: 780 }}>
          Revenue Floor is a working front end for the kind of app Letter AI sells: coach a deal, practise the hard call, find the right content. Everything runs
          against a real API with synthetic data. Built the way the posting describes: React, Redux, Material UI, TypeScript, caching and tests.
        </Typography>
        <Stack direction={{ xs: "column", sm: "row" }} spacing={1.5} sx={{ mt: 3 }}>
          <Button component={RouterLink} to="/deals/D-104" size="large" variant="contained" endIcon={<ArrowForwardIcon />} data-testid="start-walk" onClick={() => dispatch(ui.actions.setWalkOpen(true))}>
            Start with the at-risk deal
          </Button>
          <Button component={RouterLink} to="/engineering" size="large" variant="outlined">
            Skip to the engineering
          </Button>
        </Stack>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 2 }}>
          About three minutes. The guided walk keeps your place: it sits under the menu on a laptop and behind the Walk button on a phone.
        </Typography>
      </Box>

      <Grid container spacing={2} component="section" aria-label="Workspaces">
        {SPACES.map((s) => (
          <Grid key={s.to} size={{ xs: 12, md: 4 }}>
            <Card sx={{ height: "100%" }}>
              <CardActionArea component={RouterLink} to={s.to} sx={{ height: "100%", alignItems: "flex-start" }} data-card={s.tab}>
                <CardContent>
                  <Typography variant="h6" component="h2">
                    {s.title}
                  </Typography>
                  <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                    {s.text}
                  </Typography>
                </CardContent>
              </CardActionArea>
            </Card>
          </Grid>
        ))}
      </Grid>

      <Box component="section" aria-labelledby="fit-h">
        <Typography id="fit-h" variant="h5" component="h2" sx={{ mb: 1.5 }}>
          Why this fits the Letter AI posting
        </Typography>
        <TableContainer component={Card}>
          <Table size="small" aria-label="Posting requirements and where this demo shows them">
            <TableHead>
              <TableRow>
                <TableCell sx={{ width: { md: "32%" } }}>The posting asks for</TableCell>
                <TableCell>Where it is here</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {FIT.map(([a, b]) => (
                <TableRow key={a}>
                  <TableCell component="th" scope="row" sx={{ fontWeight: 650, verticalAlign: "top" }}>
                    {a}
                  </TableCell>
                  <TableCell>{b}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      </Box>

      <Box component="section" aria-labelledby="not-h">
        <Typography id="not-h" variant="h5" component="h2" sx={{ mb: 1 }}>
          What this does not claim
        </Typography>
        <Typography variant="body2" color="text.secondary" component="div">
          <ul style={{ margin: 0, paddingLeft: 20 }}>
            <li>It is not Letter AI&apos;s product or code, and none of its data. Every company, person, deal and asset here is synthetic.</li>
            <li>The writer and the buyer are rules, not a model: that keeps the demo free and repeatable. The streaming and validation layers are what a model would plug into.</li>
            <li>It runs in one small container, not on AWS. The README lists what a production deployment would add.</li>
          </ul>
        </Typography>
      </Box>
      <Typography variant="caption" color="text.secondary">
        {AFFILIATION} All data is synthetic.
      </Typography>
    </Stack>
  );
}
