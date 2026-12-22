import {
  Alert, AlertDescription, AlertIcon, Badge, Box, Button, Code, Container, FormControl, FormLabel, Heading, HStack,
  Select, SimpleGrid, Switch, Table, TableContainer, Tbody, Td, Text, Textarea, Th, Thead, Tr, Wrap,
} from "@chakra-ui/react";
import Head from "next/head";
import { useState, type ReactNode } from "react";
import { PLANS, PlanCard, releaseCheck, MIN_TEXT_CONTRAST, type KitTheme } from "../kit";
import type { Verdict } from "../lib/experiment";

const ACCENTS = [
  { name: "Berry", hex: "#97266d" },
  { name: "Blush", hex: "#f687b3" },
  { name: "Plum", hex: "#553c9a" },
  { name: "Coral", hex: "#f56565" },
];
const SKIP_LABELS = ["Skip this month", "Pause my box", "Not this time"];
const SAMPLE_PROMPT = "Member jo@example.com (card 4111 1111 1111 1111, phone 415-555-0142) wants a fragrance-free routine for dry skin.";

function Section({ title, note, children }: { title: string; note: string; children: ReactNode }) {
  return (
    <Box as="section" bg="white" borderWidth="1px" borderRadius="xl" p={{ base: 4, md: 5 }} minW={0}>
      <Heading size="md">{title}</Heading>
      <Text fontSize="sm" color="gray.600" mt={1} mb={4}>{note}</Text>
      {children}
    </Box>
  );
}

function Kit() {
  const [live, setLive] = useState<KitTheme>({ accent: "#97266d", skipLabel: SKIP_LABELS[0], version: 1 });
  const [accent, setAccent] = useState("#97266d");
  const [label, setLabel] = useState(SKIP_LABELS[0]);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const release = () => {
    const check = releaseCheck(accent);
    if (!check.ok) {
      setMessage({ ok: false, text: `Release blocked: white text on this color has contrast ${check.ratio}:1, below ${MIN_TEXT_CONTRAST}:1. All three storefronts stay on v${live.version}.` });
      return;
    }
    setLive({ accent, skipLabel: label, version: live.version + 1 });
    setMessage({ ok: true, text: `Released v${live.version + 1} to all three storefronts (contrast ${check.ratio}:1).` });
  };

  return (
    <Section title="1. One component library, three product teams" note="Each card is the same PlanCard component. A change is made once, checked once, and reaches every team.">
      <Wrap spacing={3} align="flex-end" mb={3}>
        <FormControl w="auto" maxW="100%">
          <FormLabel fontSize="sm">Accent color</FormLabel>
          <Select size="sm" value={accent} onChange={(e) => setAccent(e.target.value)}>
            {ACCENTS.map((a) => <option key={a.hex} value={a.hex}>{a.name}</option>)}
          </Select>
        </FormControl>
        <FormControl w="auto" maxW="100%">
          <FormLabel fontSize="sm">Skip button wording</FormLabel>
          <Select size="sm" value={label} onChange={(e) => setLabel(e.target.value)}>
            {SKIP_LABELS.map((l) => <option key={l}>{l}</option>)}
          </Select>
        </FormControl>
        <Button size="sm" colorScheme="purple" onClick={release}>Check and release</Button>
      </Wrap>
      {message && (
        <Alert status={message.ok ? "success" : "error"} mb={3} fontSize="sm" borderRadius="md">
          <AlertIcon /><AlertDescription>{message.text}</AlertDescription>
        </Alert>
      )}
      <SimpleGrid columns={{ base: 1, sm: 3 }} spacing={3}>
        {PLANS.map((p) => <PlanCard key={p.id} plan={p} theme={live} />)}
      </SimpleGrid>
    </Section>
  );
}

type Run = Verdict & { cache: boolean };

function Experiment() {
  const [cache, setCache] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Run | null>(null);
  const [error, setError] = useState("");

  const send = async () => {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const r = await fetch("/api/traffic", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ cache }) });
      const body = await r.json();
      if (!r.ok) setError(body.error ?? "The run failed.");
      else setResult({ ...body, cache });
    } catch {
      setError("The run failed.");
    }
    setBusy(false);
  };

  return (
    <Section title="2. Should product picks ship to every member?" note="Half the members get version B of the add-on step. The gateway assigns the group and measures add-ons, errors and speed. A lift only ships if it does not slow the page.">
      <Wrap spacing={4} align="center" mb={3}>
        <Button size="sm" colorScheme="purple" onClick={send} isLoading={busy} loadingText="Sending members">Send 400 members through the gateway</Button>
        <HStack>
          <Switch id="cache" isChecked={cache} onChange={(e) => setCache(e.target.checked)} />
          <FormLabel htmlFor="cache" fontSize="sm" m={0}>Cache the product picks</FormLabel>
        </HStack>
      </Wrap>
      {error && <Alert status="warning" fontSize="sm"><AlertIcon />{error}</Alert>}
      {result && (
        <>
          <Alert status={result.decision === "ship" ? "success" : "warning"} mb={3} borderRadius="md" fontSize="sm" data-testid="verdict">
            <AlertIcon />
            <AlertDescription>
              <Badge mr={2} colorScheme={result.decision === "ship" ? "green" : "orange"}>{result.decision === "ship" ? "Ship B" : result.decision === "hold" ? "Hold B" : "Keep running"}</Badge>
              {result.reason} Cache was {result.cache ? "on" : "off"}.
            </AlertDescription>
          </Alert>
          <TableContainer overflowX="auto">
            <Table size="sm" sx={{ "th, td": { px: 2 } }}>
              <Thead><Tr><Th>Group</Th><Th isNumeric>Members</Th><Th isNumeric>Added a product</Th><Th isNumeric>p95 ms</Th><Th isNumeric>Errors</Th></Tr></Thead>
              <Tbody>
                {result.arms.map((a) => (
                  <Tr key={a.variant}>
                    <Td>{a.variant === "A" ? "A: no picks" : "B: product picks"}</Td>
                    <Td isNumeric>{a.members}</Td>
                    <Td isNumeric>{(a.rate * 100).toFixed(1)}%</Td>
                    <Td isNumeric>{a.p95}</Td>
                    <Td isNumeric>{a.errors}</Td>
                  </Tr>
                ))}
              </Tbody>
            </Table>
          </TableContainer>
        </>
      )}
    </Section>
  );
}

function Limit() {
  const [codes, setCodes] = useState<number[]>([]);
  const [busy, setBusy] = useState(false);

  const hammer = async () => {
    setBusy(true);
    const member = `visitor-${Math.random().toString(36).slice(2, 8)}`;
    const seen: number[] = [];
    for (let i = 0; i < 8; i++) {
      const r = await fetch("/api/store/skip", { method: "POST", headers: { "x-member-id": member } });
      seen.push(r.status);
      setCodes([...seen]);
    }
    setBusy(false);
  };

  return (
    <Section title="3. Gateway limit on the skip button" note="The gateway allows 5 skip requests a minute per member, before the request reaches the app.">
      <Button size="sm" colorScheme="purple" onClick={hammer} isLoading={busy}>Press skip 8 times as one member</Button>
      <Wrap mt={3} data-testid="codes">
        {codes.map((c, i) => <Badge key={i} colorScheme={c === 200 ? "green" : "red"}>{c === 200 ? "200 accepted" : `${c} refused`}</Badge>)}
      </Wrap>
    </Section>
  );
}

function Guard() {
  const [prompt, setPrompt] = useState(SAMPLE_PROMPT);
  const [out, setOut] = useState<{ status: number; text: string; redactions: string | null } | null>(null);

  const send = async () => {
    const r = await fetch("/api/store/assist", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ prompt }) });
    const body = await r.json();
    setOut({ status: r.status, text: body.received ?? body.error, redactions: r.headers.get("x-redactions") });
  };

  return (
    <Section title="4. Guard rail for AI features" note="Any team's AI prompt passes the same gateway rule first: personal details are removed and long prompts are refused. No model is called here; you see what a model would receive.">
      <Textarea aria-label="Prompt" value={prompt} onChange={(e) => setPrompt(e.target.value)} fontSize="sm" rows={3} mb={3} />
      <Button size="sm" colorScheme="purple" onClick={send}>Send through gateway</Button>
      {out && (
        <Box mt={3} data-testid="guard">
          <Text fontSize="sm" mb={1}>{out.status === 200 ? `The model would receive this (${out.redactions} removed):` : `Refused (${out.status}):`}</Text>
          <Code display="block" whiteSpace="pre-wrap" wordBreak="break-word" p={3}>{out.text}</Code>
        </Box>
      )}
    </Section>
  );
}

export default function Home() {
  return (
    <>
      <Head>
        <title>Member box platform</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>
      <Container maxW="6xl" py={6} px={{ base: 3, md: 6 }}>
        <Heading size="lg">Member box platform</Heading>
        <Text mt={1} mb={5} color="gray.700">
          The shared layer under a beauty box subscription: one Chakra component library for three storefronts, and a Kong gateway with Lua plugins that runs experiments, limits abuse and cleans AI prompts. All members and prices are invented.
        </Text>
        <SimpleGrid columns={{ base: 1, lg: 2 }} spacing={4} alignItems="start">
          <Kit />
          <Experiment />
          <Limit />
          <Guard />
        </SimpleGrid>
      </Container>
    </>
  );
}
