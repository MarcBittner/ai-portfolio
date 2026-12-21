import { useMemo, useState } from "react";
import { canPublish, runAudit } from "./audit";
import { BASELINE, THEMES, TokenName, Tokens, cssVars, diffTokens, suggestBump } from "./tokens";
import { Badge, Button, ButtonSize, ButtonVariant, Card, TextField } from "./ui";

type Tab = "components" | "tokens" | "release";
const TABS: { id: Tab; label: string }[] = [
  { id: "components", label: "1 · Components" },
  { id: "tokens", label: "2 · Tokens & themes" },
  { id: "release", label: "3 · Quality gate & release" },
];
const COLOR_TOKENS: TokenName[] = ["surface", "ink", "muted", "brand", "brandInk", "line", "danger"];

function usage(v: ButtonVariant, s: ButtonSize, iconOnly: boolean, label: string, disabled: boolean): string {
  const props = [`variant="${v}"`, `size="${s}"`, iconOnly && label ? `aria-label="${label}"` : "", disabled ? "disabled" : ""].filter(Boolean);
  return `<Button ${props.join(" ")}>${iconOnly ? "✚" : label || "Save"}</Button>`;
}

export default function App() {
  const [tab, setTab] = useState<Tab>("components");
  const [tokens, setTokens] = useState<Tokens>(THEMES.light);
  const [variant, setVariant] = useState<ButtonVariant>("primary");
  const [size, setSize] = useState<ButtonSize>("md");
  const [disabled, setDisabled] = useState(false);
  const [iconOnly, setIconOnly] = useState(false);
  const [btnLabel, setBtnLabel] = useState("Save changes");
  const [fieldLabel, setFieldLabel] = useState("Device name");
  const [published, setPublished] = useState<string | null>(null);

  const spec = { iconOnlyButtonLabel: iconOnly ? btnLabel : "ok", fieldLabel };
  const checks = useMemo(() => runAudit(tokens, spec), [tokens, iconOnly, btnLabel, fieldLabel]);
  const ok = canPublish(checks);
  const changes = diffTokens(BASELINE, tokens);
  const failures = checks.filter((c) => !c.pass).length;
  const bump = suggestBump(changes, failures);

  const setToken = (name: TokenName, value: string | number) => {
    setPublished(null);
    setTokens((t) => ({ ...t, [name]: value }));
  };

  return (
    <div style={cssVars(tokens)} className="min-h-screen bg-surface text-ink">
      <header className="border-b border-line p-4">
        <h1 className="text-2xl font-bold">Design system workbench</h1>
        <p className="max-w-3xl text-muted">
          A small UI platform in one page: composable React + TypeScript components, design tokens and themes,
          and an automated accessibility gate that decides whether a change can ship. Click through the three tabs (about 3 minutes).
        </p>
        <nav className="mt-3 flex flex-wrap gap-2" role="tablist" aria-label="Workbench sections">
          {TABS.map((t) => (
            <Button key={t.id} role="tab" aria-selected={tab === t.id} variant={tab === t.id ? "primary" : "secondary"} size="sm" onClick={() => setTab(t.id)}>
              {t.label}
            </Button>
          ))}
        </nav>
      </header>

      <main className="grid gap-4 p-4 md:grid-cols-2">
        {tab === "components" && (
          <>
            <Card>
              <Card.Header>Button playground</Card.Header>
              <Card.Body>
                <div className="grid gap-3">
                  <div className="flex flex-wrap gap-3">
                    <label className="text-sm">Variant{" "}
                      <select value={variant} onChange={(e) => setVariant(e.target.value as ButtonVariant)} className="border border-line bg-surface">
                        <option>primary</option><option>secondary</option><option>danger</option>
                      </select>
                    </label>
                    <label className="text-sm">Size{" "}
                      <select value={size} onChange={(e) => setSize(e.target.value as ButtonSize)} className="border border-line bg-surface">
                        <option>sm</option><option>md</option>
                      </select>
                    </label>
                    <label className="text-sm"><input type="checkbox" checked={disabled} onChange={(e) => setDisabled(e.target.checked)} /> disabled</label>
                    <label className="text-sm"><input type="checkbox" checked={iconOnly} onChange={(e) => setIconOnly(e.target.checked)} /> icon only</label>
                  </div>
                  <TextField label="Button label / aria-label" value={btnLabel} onChange={(e) => setBtnLabel(e.target.value)} />
                  <div className="rounded-ds border border-line p-4" data-testid="preview">
                    <Button variant={variant} size={size} disabled={disabled} aria-label={iconOnly ? btnLabel || undefined : undefined}>
                      {iconOnly ? "✚" : btnLabel || "Save"}
                    </Button>
                  </div>
                  <pre className="overflow-x-auto rounded-ds border border-line p-2 text-sm" data-testid="usage">{usage(variant, size, iconOnly, btnLabel, disabled)}</pre>
                  <p className="text-sm text-muted">
                    Clear the label with “icon only” on: the accessible-name rule on tab 3 fails and the release is blocked.
                  </p>
                </div>
              </Card.Body>
            </Card>
            <Card>
              <Card.Header>Form field <Badge>composable</Badge></Card.Header>
              <Card.Body>
                <div className="grid gap-3">
                  <TextField label={fieldLabel} placeholder="edge-router-01" />
                  <TextField label="Management IP" defaultValue="10.0.0" error="Enter a full IPv4 address." />
                  <TextField label="Field label shown above (clear it to break the gate)" value={fieldLabel} onChange={(e) => setFieldLabel(e.target.value)} />
                </div>
              </Card.Body>
            </Card>
          </>
        )}

        {tab === "tokens" && (
          <>
            <Card>
              <Card.Header>Themes</Card.Header>
              <Card.Body>
                <div className="flex flex-wrap gap-2">
                  {Object.keys(THEMES).map((name) => (
                    <Button key={name} variant="secondary" size="sm" onClick={() => { setTokens(THEMES[name]); setPublished(null); }}>{name}</Button>
                  ))}
                </div>
                <p className="mt-2 text-sm text-muted">Switching a theme rewrites CSS variables; every component restyles with no code change. “off-brand” is a lighter palette that looks fine and fails accessibility.</p>
                <div className="mt-3 grid gap-2">
                  {COLOR_TOKENS.map((n) => (
                    <label key={n} className="flex items-center gap-2 text-sm">
                      <input type="color" aria-label={`${n} color`} value={tokens[n] as string} onChange={(e) => setToken(n, e.target.value)} />
                      <span className="w-20">{n}</span><code>{tokens[n]}</code>
                    </label>
                  ))}
                  <label className="flex items-center gap-2 text-sm">
                    <input type="range" min={0} max={24} aria-label="radius" value={tokens.radius} onChange={(e) => setToken("radius", Number(e.target.value))} />
                    <span className="w-20">radius</span><code>{tokens.radius}px</code>
                  </label>
                </div>
              </Card.Body>
            </Card>
            <Card>
              <Card.Header>Live preview</Card.Header>
              <Card.Body>
                <div className="grid gap-3">
                  <div className="flex gap-2"><Button>Primary</Button><Button variant="secondary">Secondary</Button><Button variant="danger">Delete</Button></div>
                  <TextField label="Site name" defaultValue="HQ" />
                  <TextField label="VLAN" defaultValue="abc" error="VLAN must be a number." />
                  <p className="text-muted">Secondary text sample: last synced 4 minutes ago.</p>
                </div>
              </Card.Body>
            </Card>
          </>
        )}

        {tab === "release" && (
          <>
            <Card>
              <Card.Header>Accessibility gate <Badge>{failures === 0 ? "all checks pass" : `${failures} failing`}</Badge></Card.Header>
              <Card.Body>
                <ul className="grid gap-1" data-testid="checks">
                  {checks.map((c) => (
                    <li key={c.id} className="flex flex-wrap items-baseline gap-2 text-sm">
                      <strong>{c.pass ? "PASS" : "FAIL"}</strong><span>{c.rule}</span><code className="text-muted">{c.detail}</code>
                    </li>
                  ))}
                </ul>
              </Card.Body>
            </Card>
            <Card>
              <Card.Header>Release</Card.Header>
              <Card.Body>
                <p className="text-sm">Changes against the published theme: <strong>{changes.length}</strong>. Suggested version bump: <strong data-testid="bump">{bump}</strong></p>
                <ul className="my-2 list-disc pl-5 text-sm">
                  {changes.map((c) => <li key={c.name}>{c.name}: <code>{String(c.from)}</code> → <code>{String(c.to)}</code></li>)}
                  {changes.length === 0 && <li>No token changes.</li>}
                </ul>
                <Button disabled={!ok || changes.length === 0} onClick={() => setPublished(`tokens ${bump} release queued with ${changes.length} change(s)`)}>
                  Publish theme
                </Button>
                {!ok && <p role="alert" className="mt-2 text-sm text-danger">Blocked: fix the failing checks first (try the “light” theme on tab 2).</p>}
                {ok && changes.length === 0 && <p className="mt-2 text-sm text-muted">Change a token on tab 2 to have something to publish.</p>}
                {published && <p role="status" className="mt-2 text-sm">{published}</p>}
              </Card.Body>
            </Card>
          </>
        )}
      </main>
    </div>
  );
}
