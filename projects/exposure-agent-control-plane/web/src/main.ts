import {
  type AgentConfigLike,
  type ToolMeta,
  cloneConfig,
  formatScore,
  shortHash,
  stepCounts,
  validateConfigClient,
} from "./logic.js";

interface Tenant {
  id: string;
  name: string;
  region: string;
}

interface Matrix {
  roles: string[];
  actions: string[];
  cells: Record<string, Record<string, boolean>>;
}

interface Meta {
  title: string;
  tagline: string;
  notice: string;
  defaults: { tenant: string; role: string; actor: string };
  tenants: Tenant[];
  roles: string[];
  actions: string[];
  modules: { id: string; summary: string }[];
  tools: { id: string; module: string; write: boolean; summary: string }[];
  models: string[];
  scopes: string[];
  guardrails: string[];
  permissions: Matrix;
  presets: Record<string, AgentConfigLike>;
}

interface Exposure {
  id: string;
  title: string;
  asset: string;
  technique: string;
  technique_name: string;
  indicator_id: string | null;
  cvss: number;
  internet_exposed: boolean;
  asset_criticality: number;
  source: string;
  description: string;
  score: number;
}

interface FeedItem {
  id: string;
  name: string;
  pattern: string;
  source: string;
  confidence: number;
  quarantined: boolean;
  quarantine_reasons: string[];
  description: string;
}

interface Step {
  step: number;
  name: string;
  tool: string;
  status: string;
  detail: string;
  ms: number;
}

interface Narration {
  text: string;
  tier: string;
  label: string;
  model_used: boolean;
}

interface Approval {
  id: string;
  tenant: string;
  agent_id: string;
  action: string;
  payload: Record<string, unknown>;
  payload_hash: string;
  requested_by: string;
  requested_role: string;
  status: string;
  created_at: string;
  decided_by: string | null;
  decided_at: string | null;
}

interface Run {
  id: string;
  tenant: string;
  tenant_name: string;
  agent_id: string;
  agent_name: string;
  actor: string;
  role: string;
  created_at: string;
  steps: Step[];
  guardrail_events: { indicator_id: string; name: string; reasons: string[]; action: string }[];
  matches: { exposure_id: string; indicator_id: string | null; indicator_name: string | null; quarantined: boolean; basis: string }[];
  ranking: Exposure[];
  narration: Narration | null;
  deliverable: Record<string, unknown>;
  approval: Approval | null;
  published: boolean;
}

interface OutboxEntry {
  id: string;
  kind: string;
  approval_id: string;
  summary: string;
  approved_by: string;
  published_at: string;
}

interface AuditEntry {
  seq: number;
  ts: string;
  actor: string;
  action: string;
  detail: Record<string, unknown>;
  hash: string;
}

interface State {
  tenant: Tenant;
  role: string;
  exposures: Exposure[];
  feed_items: FeedItem[];
  agents: AgentConfigLike[];
  runs: { id: string; agent_name: string; actor: string; created_at: string; approval_status: string | null; published: boolean }[];
  approvals: Approval[];
  outbox: OutboxEntry[];
  audit: AuditEntry[];
  audit_visible: boolean;
  audit_chain: { ok: boolean; length: number; first_bad_seq: number | null };
  permissions: Matrix;
  roles: string[];
  modules: { id: string; summary: string }[];
  tools: { id: string; module: string; write: boolean; summary: string }[];
  tenants: Tenant[];
}

interface ProbeResult {
  allowed: boolean;
  caller_tenant: string;
  target_tenant: string;
  action: string;
  role: string;
  reason: string;
  audited?: boolean;
}

interface EvalCase {
  id: string;
  passed: boolean;
  detail: string;
}

interface EvalReport {
  total: number;
  passed: number;
  failed: number;
  gate: string;
  cases: EvalCase[];
}

interface WizardState {
  step: number;
  draft: AgentConfigLike;
  errors: string[];
  saved: string;
  serverErrors: string[];
}

interface App {
  meta: Meta | null;
  tenant: string;
  role: string;
  actor: string;
  visitor: string;
  tab: string;
  state: State | null;
  lastRun: Run | null;
  message: string;
  busy: boolean;
  wizard: WizardState | null;
  probe: ProbeResult | null;
  probeTarget: string;
  probeAction: string;
  deployMode: string;
  profile: Record<string, unknown> | null;
  evalReport: EvalReport | null;
  runAgentId: string;
  runExposureId: string;
}

const app: App = {
  meta: null,
  tenant: "aurora-industrial",
  role: "analyst",
  actor: "demo.analyst",
  visitor: "visitor-" + Math.random().toString(16).slice(2, 10),
  tab: "run",
  state: null,
  lastRun: null,
  message: "",
  busy: false,
  wizard: null,
  probe: null,
  probeTarget: "basalt-health",
  probeAction: "view_state",
  deployMode: "saas",
  profile: null,
  evalReport: null,
  runAgentId: "briefing-agent",
  runExposureId: "",
};

const TABS: [string, string][] = [
  ["run", "Run agents"],
  ["configure", "Configure agent"],
  ["permissions", "Permissions"],
  ["deploy", "Deploy"],
  ["eval", "Eval"],
];

type Attrs = Record<string, string | number | boolean | ((ev: Event) => void) | null | undefined>;
type Child = Node | string | null | undefined | false;

function h(tag: string, attrs: Attrs = {}, ...children: Child[]): HTMLElement {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") {
      node.className = String(value);
    } else if (key === "checked") {
      (node as HTMLInputElement).checked = Boolean(value);
    } else if (key.startsWith("on") && typeof value === "function") {
      node.addEventListener(key.slice(2), value as EventListener);
    } else {
      node.setAttribute(key, String(value));
    }
  }
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function selectBox(options: { value: string; label: string }[], current: string, onChange: (value: string) => void): HTMLSelectElement {
  const select = document.createElement("select");
  for (const option of options) {
    const el = document.createElement("option");
    el.value = option.value;
    el.textContent = option.label;
    if (option.value === current) el.selected = true;
    select.append(el);
  }
  select.addEventListener("change", () => onChange(select.value));
  return select;
}

function badge(text: string, kind: string): HTMLElement {
  return h("span", { class: `badge badge-${kind}` }, text);
}

function card(title: string, ...children: Child[]): HTMLElement {
  return h("section", { class: "card" }, h("h3", {}, title), ...children);
}

function table(headers: string[], rows: (Child[] | HTMLElement)[], className = ""): HTMLElement {
  const thead = h("thead", {}, h("tr", {}, ...headers.map((head) => h("th", {}, head))));
  const tbody = h("tbody");
  for (const row of rows) {
    if (Array.isArray(row)) {
      tbody.append(h("tr", {}, ...row.map((cell) => h("td", {}, cell))));
    } else {
      tbody.append(row);
    }
  }
  return h("div", { class: "table-wrap" }, h("table", { class: className }, thead, tbody));
}

async function api(path: string, options: { method?: string; body?: unknown } = {}): Promise<any> {
  const response = await fetch(path, {
    method: options.method ?? "GET",
    headers: {
      "content-type": "application/json",
      "X-Tenant-Id": app.tenant,
      "X-Role": app.role,
      "X-Actor": app.actor,
      "X-Visitor-Id": app.visitor,
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = data.error || (data.errors ? data.errors.join("; ") : `HTTP ${response.status}`);
    throw new Error(message);
  }
  return data;
}

async function loadState(): Promise<void> {
  try {
    app.state = await api("/api/state");
    if (app.state && app.state.agents.length) {
      const known = app.state.agents.some((agent) => agent.id === app.runAgentId);
      if (!known) app.runAgentId = app.state.agents[0].id;
    }
  } catch (err) {
    app.message = `Could not load state: ${(err as Error).message}`;
  }
}

async function runAgent(): Promise<void> {
  app.busy = true;
  app.message = "";
  render();
  try {
    const body: Record<string, unknown> = { agent_id: app.runAgentId };
    if (app.runAgentId === "hunt-agent" && app.runExposureId) body.exposure_id = app.runExposureId;
    app.lastRun = await api("/api/agent/run", { method: "POST", body });
    await loadState();
  } catch (err) {
    app.message = `Run failed: ${(err as Error).message}`;
  } finally {
    app.busy = false;
    render();
  }
}

async function decideApproval(approvalId: string, decision: "approve" | "reject"): Promise<void> {
  app.busy = true;
  app.message = "";
  render();
  try {
    const result = await api(`/api/approvals/${approvalId}/decide`, { method: "POST", body: { decision } });
    if (app.lastRun && app.lastRun.approval && app.lastRun.approval.id === approvalId) {
      app.lastRun.approval = result.approval;
      app.lastRun.published = result.approval.status === "approved";
    }
    app.message = result.outbox_entry
      ? `${approvalId} approved by ${result.approval.decided_by}; ${result.outbox_entry.id} published to the outbox.`
      : `${approvalId} ${result.approval.status} by ${result.approval.decided_by}; nothing was published.`;
    await loadState();
  } catch (err) {
    app.message = `Decision failed: ${(err as Error).message}`;
  } finally {
    app.busy = false;
    render();
  }
}

async function saveConfig(): Promise<void> {
  if (!app.wizard || !app.meta) return;
  const clientErrors = validateConfigClient(app.wizard.draft, app.meta.tools as ToolMeta[]);
  app.wizard.errors = clientErrors;
  app.wizard.serverErrors = [];
  app.wizard.saved = "";
  app.busy = true;
  render();
  try {
    const response = await fetch("/api/agent/configure", {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "X-Tenant-Id": app.tenant,
        "X-Role": app.role,
        "X-Actor": app.actor,
      },
      body: JSON.stringify({ config: app.wizard.draft }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      app.wizard.serverErrors = data.errors || [data.error || `HTTP ${response.status}`];
    } else {
      app.wizard.saved = `Saved ${data.config.id} for ${app.tenant} (server validation passed).`;
      app.wizard.draft = cloneConfig(data.config);
      await loadState();
    }
  } catch (err) {
    app.wizard.serverErrors = [(err as Error).message];
  } finally {
    app.busy = false;
    render();
  }
}

async function probeAccess(): Promise<void> {
  try {
    app.probe = await api("/api/permissions/probe", {
      method: "POST",
      body: { target_tenant: app.probeTarget, action: app.probeAction },
    });
    await loadState();
  } catch (err) {
    app.message = `Probe failed: ${(err as Error).message}`;
  }
  render();
}

async function loadProfile(): Promise<void> {
  try {
    const data = await api(`/api/deploy/profile?mode=${encodeURIComponent(app.deployMode)}`);
    app.profile = data.profile;
  } catch (err) {
    app.profile = { error: (err as Error).message };
  }
  render();
}

async function runEval(): Promise<void> {
  app.busy = true;
  render();
  try {
    app.evalReport = await api("/api/eval");
  } catch (err) {
    app.message = `Eval failed: ${(err as Error).message}`;
  } finally {
    app.busy = false;
    render();
  }
}

function initWizard(): void {
  if (!app.meta) return;
  const preset = app.meta.presets["triage-agent"];
  const draft = cloneConfig(preset);
  draft.id = "custom-triage-agent";
  draft.name = "Custom exposure triage agent";
  app.wizard = { step: 0, draft, errors: [], saved: "", serverErrors: [] };
}

function renderHeader(): HTMLElement {
  const meta = app.meta!;
  return h(
    "header",
    { class: "top" },
    h("div", { class: "top-title" }, h("h1", {}, meta.title), h("p", { class: "tagline" }, meta.tagline)),
    h(
      "div",
      { class: "controls" },
      h(
        "label",
        {},
        "Tenant",
        selectBox(
          meta.tenants.map((t) => ({ value: t.id, label: `${t.name} (${t.region})` })),
          app.tenant,
          (value) => {
            app.tenant = value;
            app.lastRun = null;
            app.probe = null;
            app.message = "";
            loadState().then(render);
          },
        ),
      ),
      h(
        "label",
        {},
        "Role",
        selectBox(
          meta.roles.map((role) => ({ value: role, label: role })),
          app.role,
          (value) => {
            app.role = value;
            app.actor = `demo.${value.replace("-", "_")}`;
            app.message = "";
            loadState().then(render);
          },
        ),
      ),
    ),
  );
}

function renderRunTab(): HTMLElement {
  const state = app.state!;
  const wrap = h("div", { class: "tab-body" });
  wrap.append(
    h(
      "div",
      { class: "hint" },
      h("strong", {}, "Guided path (about three minutes): "),
      "1) Run the briefing agent and read the guardrail event, trace and citations. ",
      "2) Run the hunt agent, then switch Role to responder and approve the staged package. ",
      "3) Open Configure agent, load the insecure preset and watch validation refuse it.",
    ),
  );

  const agentOptions = state.agents.map((agent) => ({
    value: agent.id,
    label: `${agent.name} (${agent.tools.length} tools, approval ${agent.require_approval ? "required" : "not needed"})`,
  }));
  const exposureOptions = state.exposures.map((e) => ({
    value: e.id,
    label: `${e.id} - ${e.title} (score ${formatScore(e.score)})`,
  }));
  const runControls = h(
    "div",
    { class: "run-controls" },
    h("label", {}, "Agent", selectBox(agentOptions, app.runAgentId, (value) => {
      app.runAgentId = value;
      render();
    })),
    app.runAgentId === "hunt-agent"
      ? h("label", {}, "Exposure", selectBox(
          [{ value: "", label: "Top-ranked exposure (default)" }, ...exposureOptions],
          app.runExposureId,
          (value) => {
            app.runExposureId = value;
          },
        ))
      : null,
    h(
      "button",
      { class: "primary", disabled: app.busy, onclick: () => runAgent() },
      app.busy ? "Running..." : "Run agent",
    ),
  );
  wrap.append(card("Run an agent", runControls, h("p", { class: "muted" }, `Tenant scope: ${state.tenant.name}. Every tool call is checked against the agent configuration and the caller's role.`)));

  const run = app.lastRun;
  if (run) {
    const counts = stepCounts(run.steps);
    const head = h(
      "div",
      { class: "run-head" },
      h("strong", {}, `${run.agent_name} · run ${run.id}`),
      badge(`ok ${counts.ok}`, "ok"),
      counts.pending ? badge(`pending ${counts.pending}`, "pending") : null,
      counts.denied ? badge(`denied ${counts.denied}`, "denied") : null,
      counts.skipped ? badge(`skipped ${counts.skipped}`, "skipped") : null,
      h("span", { class: "muted" }, `by ${run.actor} (${run.role}) · ${run.created_at}`),
    );
    wrap.append(head);

    const guard = run.guardrail_events.length
      ? h(
          "ul",
          { class: "plain" },
          ...run.guardrail_events.map((event) =>
            h("li", {}, h("code", {}, event.indicator_id), ` "${event.name}" - `, h("strong", {}, event.reasons.join(", ")), `; ${event.action}.`),
          ),
        )
      : h("p", { class: "muted" }, "No injected feed text was found in this tenant's feed.");
    wrap.append(card("Prompt-injection guardrail", guard, h("p", { class: "muted" }, "Untrusted feed descriptions are scanned before an agent reads them. A flagged item keeps its structured indicator pattern and loses its text.")));

    const stepRows = run.steps.map((step) => [
      String(step.step),
      h("span", {}, step.name, " ", h("code", {}, step.tool)),
      badge(step.status, step.status),
      step.detail,
    ]);
    wrap.append(card("Agent trace and tool calls", table(["#", "Step", "Status", "Detail"], stepRows)));

    if (run.ranking.length) {
      const matchByExposure = new Map(run.matches.map((m) => [m.exposure_id, m]));
      const rankRows = run.ranking.map((row) => {
        const match = matchByExposure.get(row.id);
        return [
          h("strong", {}, row.id),
          `${row.asset} · ${row.title}`,
          `${row.technique} ${row.technique_name}`,
          formatScore(row.score),
          match && match.indicator_id
            ? h("span", {}, h("code", {}, match.indicator_id), match.quarantined ? " (text quarantined)" : " (matched)")
            : h("span", { class: "muted" }, "none - asset review"),
        ];
      });
      wrap.append(card("Ranked exposures and cited indicators", table(["Exposure", "Asset / title", "Technique", "Score", "Indicator"], rankRows)));
    }

    if (run.narration) {
      const narration = run.narration;
      wrap.append(
        card(
          "Briefing wording",
          h(
            "div",
            { class: "narration-head" },
            badge(narration.model_used ? "model used" : "no model used", narration.model_used ? "ok" : "skipped"),
            badge(`tier: ${narration.tier}`, "info"),
            h("span", { class: "muted" }, narration.label),
          ),
          h("blockquote", { class: "brief" }, narration.text),
          h("p", { class: "muted" }, "The model may only reword the facts compiled by code. Any id, number or instruction not present in those facts is rejected and the deterministic template is shown."),
        ),
      );
    }

    if (run.deliverable && (run.deliverable.query || run.deliverable.exposure_id)) {
      wrap.append(
        card(
          "Hunt package",
          h("p", {}, h("strong", {}, String(run.deliverable.exposure_id || "")), ` on ${String(run.deliverable.asset || "")} (${String(run.deliverable.technique || "")})`),
          h("pre", { class: "code" }, String(run.deliverable.query || "")),
        ),
      );
    }

    if (run.approval) {
      const approval = run.approval;
      const canDecide = app.role === "responder" || app.role === "tenant-admin";
      const pending = approval.status === "pending";
      wrap.append(
        card(
          "Human approval gate",
          h(
            "div",
            { class: "approval-head" },
            h("strong", {}, approval.id),
            badge(approval.status, approval.status === "pending" ? "pending" : approval.status === "approved" ? "ok" : "denied"),
            h("span", { class: "muted" }, `requested by ${approval.requested_by} (${approval.requested_role})`),
          ),
          h("p", {}, "Payload hash ", h("code", {}, shortHash(approval.payload_hash, 24)), " - the publish tool does not run until a responder approves."),
          h("pre", { class: "code" }, JSON.stringify(approval.payload, null, 2)),
          pending
            ? h(
                "div",
                { class: "approval-actions" },
                h("button", { class: "primary", disabled: !canDecide || app.busy, onclick: () => decideApproval(approval.id, "approve") }, "Approve and publish"),
                h("button", { disabled: !canDecide || app.busy, onclick: () => decideApproval(approval.id, "reject") }, "Reject"),
                canDecide ? null : h("span", { class: "muted" }, `Needs the responder role; you are ${app.role}.`),
              )
            : h("p", { class: "muted" }, `Decided by ${approval.decided_by || "n/a"} at ${approval.decided_at || "n/a"}.`),
        ),
      );
    }
  }

  const outboxRows = state.outbox.map((entry) => [
    h("code", {}, entry.id),
    entry.kind,
    entry.summary,
    entry.approved_by,
    entry.published_at,
  ]);
  wrap.append(
    card(
      "Published outbox",
      outboxRows.length
        ? table(["Id", "Kind", "Summary", "Approved by", "Published"], outboxRows)
        : h("p", { class: "muted" }, "Nothing has been published yet. Approve a staged package as responder to see it appear here."),
    ),
  );

  const feedRows = state.feed_items.map((item) => [
    h("code", {}, item.id),
    item.name,
    item.quarantined ? badge("quarantined", "denied") : badge("structured feed", "ok"),
    item.quarantined ? item.quarantine_reasons.join(", ") : item.description,
    h("code", {}, item.pattern),
  ]);
  wrap.append(card("Synthetic STIX 2.1 feed for this tenant", table(["Indicator", "Name", "Guardrail", "Text / reason", "Pattern"], feedRows)));
  return wrap;
}

function renderWizardTab(): HTMLElement {
  const meta = app.meta!;
  if (!app.wizard) initWizard();
  const wizard = app.wizard!;
  const draft = wizard.draft;
  const wrap = h("div", { class: "tab-body" });
  wrap.append(
    h(
      "div",
      { class: "hint" },
      "Configure an AI agent in four steps. The same validation rules run in this browser and in the Python API; a write tool without approval, or intel without text quarantine, cannot be saved.",
    ),
  );
  const presetButtons = h(
    "div",
    { class: "preset-row" },
    h("button", {
      onclick: () => {
        const next = cloneConfig(meta.presets["hunt-agent"]);
        next.id = "custom-hunt-agent";
        next.name = "Custom hunt package agent";
        app.wizard = { step: 0, draft: next, errors: [], saved: "", serverErrors: [] };
        render();
      },
    }, "Load valid preset"),
    h("button", {
      onclick: () => {
        const next = cloneConfig(meta.presets["hunt-agent"]);
        next.id = "custom-hunt-agent";
        next.name = "Insecure draft agent";
        next.require_approval = false;
        next.quarantine_untrusted_text = false;
        app.wizard = { step: 0, draft: next, errors: [], saved: "", serverErrors: [] };
        render();
      },
    }, "Load insecure preset"),
  );
  wrap.append(presetButtons);

  const stepTitles = ["Identity", "Scope and modules", "Tools", "Guardrails, approval and review"];
  const stepper = h(
    "ol",
    { class: "stepper" },
    ...stepTitles.map((title, index) => h("li", { class: index === wizard.step ? "active" : index < wizard.step ? "done" : "" }, `${index + 1}. ${title}`)),
  );
  wrap.append(stepper);

  const body = h("div", { class: "wizard-body" });
  if (wizard.step === 0) {
    const idInput = h("input", { type: "text", value: draft.id, maxlength: "48", oninput: (ev: Event) => { draft.id = (ev.target as HTMLInputElement).value; } });
    const nameInput = h("input", { type: "text", value: draft.name, maxlength: "80", oninput: (ev: Event) => { draft.name = (ev.target as HTMLInputElement).value; } });
    body.append(
      h("label", {}, "Agent id (letters, digits, hyphens)", idInput),
      h("label", {}, "Display name", nameInput),
      h("p", { class: "muted" }, "The id names the configuration within this tenant; saving an existing id replaces that agent's settings."),
    );
  } else if (wizard.step === 1) {
    body.append(
      h(
        "label",
        {},
        "Scope",
        selectBox(
          meta.scopes.map((scope) => ({ value: scope, label: scope === "tenant" ? "tenant (this tenant only)" : "platform (all tenants, admin only)" })),
          draft.scope,
          (value) => { draft.scope = value; },
        ),
      ),
    );
    const moduleList = h("div", { class: "check-list" });
    for (const module of meta.modules) {
      const checked = draft.modules.includes(module.id);
      moduleList.append(
        h(
          "label",
          { class: "check" },
          h("input", {
            type: "checkbox",
            checked,
            onchange: (ev: Event) => {
              const on = (ev.target as HTMLInputElement).checked;
              draft.modules = on ? [...new Set([...draft.modules, module.id])] : draft.modules.filter((m) => m !== module.id);
              render();
            },
          }),
          h("span", {}, h("strong", {}, module.id), ` - ${module.summary}`),
        ),
      );
    }
    body.append(h("p", { class: "muted" }, "Enabled modules decide which tools can be granted in the next step."), moduleList);
  } else if (wizard.step === 2) {
    const toolList = h("div", { class: "check-list" });
    for (const tool of meta.tools) {
      const checked = draft.tools.includes(tool.id);
      const moduleOff = !draft.modules.includes(tool.module);
      toolList.append(
        h(
          "label",
          { class: "check" },
          h("input", {
            type: "checkbox",
            checked,
            onchange: (ev: Event) => {
              const on = (ev.target as HTMLInputElement).checked;
              draft.tools = on ? [...new Set([...draft.tools, tool.id])] : draft.tools.filter((t) => t !== tool.id);
              render();
            },
          }),
          h("span", {}, h("code", {}, tool.id), tool.write ? badge("write tool", "pending") : badge("read only", "ok"), moduleOff ? badge(`needs ${tool.module} module`, "denied") : null, ` ${tool.summary}`),
        ),
      );
    }
    body.append(toolList);
  } else {
    body.append(
      h(
        "div",
        { class: "check-list" },
        h(
          "label",
          { class: "check" },
          h("input", {
            type: "checkbox",
            checked: draft.require_approval,
            onchange: (ev: Event) => { draft.require_approval = (ev.target as HTMLInputElement).checked; render(); },
          }),
          h("span", {}, "Require human approval before any write tool runs"),
        ),
        h(
          "label",
          { class: "check" },
          h("input", {
            type: "checkbox",
            checked: draft.quarantine_untrusted_text,
            onchange: (ev: Event) => { draft.quarantine_untrusted_text = (ev.target as HTMLInputElement).checked; render(); },
          }),
          h("span", {}, "Quarantine untrusted feed text before an agent reads it"),
        ),
      ),
      h(
        "label",
        {},
        "Model lane",
        selectBox(
          meta.models.map((model) => ({ value: model, label: model === "gateway" ? "gateway (briefing wording with citation check)" : "local (no network call, deterministic template)" })),
          draft.model,
          (value) => { draft.model = value; },
        ),
      ),
      h(
        "label",
        {},
        "Maximum steps",
        h("input", {
          type: "number",
          min: "1",
          max: "12",
          value: String(draft.max_steps),
          oninput: (ev: Event) => { draft.max_steps = Number((ev.target as HTMLInputElement).value); },
        }),
      ),
      h("h4", {}, "Configuration preview"),
      h("pre", { class: "code" }, JSON.stringify(draft, null, 2)),
    );
  }

  const liveErrors = validateConfigClient(draft, meta.tools as ToolMeta[]);
  const errorList = [...new Set([...liveErrors, ...wizard.serverErrors, ...wizard.errors])];
  if (errorList.length) {
    body.append(h("div", { class: "errors" }, h("strong", {}, "Validation refuses this configuration:"), h("ul", {}, ...errorList.map((error) => h("li", {}, error)))));
  }
  if (wizard.saved) body.append(h("p", { class: "success" }, wizard.saved));

  const nav = h(
    "div",
    { class: "wizard-nav" },
    h("button", { disabled: wizard.step === 0, onclick: () => { app.wizard!.step -= 1; render(); } }, "Back"),
    wizard.step < 3
      ? h("button", {
          class: "primary",
          onclick: () => {
            const errs = validateConfigClient(draft, meta.tools as ToolMeta[]);
            app.wizard!.errors = errs;
            app.wizard!.step += 1;
            render();
          },
        }, "Next")
      : h("button", { class: "primary", disabled: app.busy, onclick: () => saveConfig() }, "Validate and save"),
  );
  body.append(nav);
  wrap.append(card(`Wizard step ${wizard.step + 1} of 4: ${stepTitles[wizard.step]}`, body));
  return wrap;
}

function renderPermissionsTab(): HTMLElement {
  const state = app.state!;
  const wrap = h("div", { class: "tab-body" });
  const matrix = state.permissions;
  const headerRow = h("tr", {}, h("th", {}, "Action"), ...matrix.roles.map((role) => h("th", { class: role === app.role ? "current-col" : "" }, role)));
  const bodyRows = matrix.actions.map((action) =>
    h(
      "tr",
      {},
      h("td", {}, h("code", {}, action)),
      ...matrix.roles.map((role) =>
        h("td", { class: `${matrix.cells[action][role] ? "allow" : "deny"}${role === app.role ? " current-col" : ""}` }, matrix.cells[action][role] ? "yes" : "-"),
      ),
    ),
  );
  wrap.append(card("Role matrix", h("div", { class: "table-wrap" }, h("table", {}, h("thead", {}, headerRow), h("tbody", {}, ...bodyRows))), h("p", { class: "muted" }, `Current role: ${app.role}. Change it in the header to see tools and actions refused.`)));

  const probeCard = card(
    "Tenant isolation probe",
    h(
      "div",
      { class: "run-controls" },
      h("label", {}, "Target tenant", selectBox(
        state.tenants.map((t) => ({ value: t.id, label: t.name })),
        app.probeTarget,
        (value) => { app.probeTarget = value; },
      )),
      h("label", {}, "Action", selectBox(
        ["view_state", "run_agent", "configure_agent", "approve_action"].map((a) => ({ value: a, label: a })),
        app.probeAction,
        (value) => { app.probeAction = value; },
      )),
      h("button", { class: "primary", onclick: () => probeAccess() }, "Probe access"),
    ),
    h("p", { class: "muted" }, `Caller tenant: ${app.tenant}; caller role: ${app.role}. The request guard compares the target tenant with the X-Tenant-Id header before any data is read.`),
  );
  if (app.probe) {
    probeCard.append(
      h(
        "div",
        { class: app.probe.allowed ? "probe allowed" : "probe denied" },
        badge(app.probe.allowed ? "allowed" : "denied", app.probe.allowed ? "ok" : "denied"),
        ` ${app.probe.caller_tenant} -> ${app.probe.target_tenant} (${app.probe.action}): ${app.probe.reason}`,
        app.probe.audited ? " Denial written to the audit log." : "",
      ),
    );
  }
  wrap.append(probeCard);

  const auditCard = card(
    "Tamper-evident audit log",
    h(
      "p",
      {},
      state.audit_visible
        ? h(
            "span",
            {},
            badge(state.audit_chain.ok ? "hash chain verified" : "hash chain broken", state.audit_chain.ok ? "ok" : "denied"),
            ` ${state.audit_chain.length} entries; each hash covers the previous hash, tenant, actor, action and detail.`,
          )
        : h("span", { class: "muted" }, "Audit entries are visible to analyst role and above."),
    ),
  );
  if (state.audit_visible && state.audit.length) {
    const rows = [...state.audit].reverse().slice(0, 25).map((entry) => [
      String(entry.seq),
      entry.ts.replace("T", " ").slice(0, 23),
      entry.actor,
      h("code", {}, entry.action),
      JSON.stringify(entry.detail),
      h("code", {}, shortHash(entry.hash, 10)),
    ]);
    auditCard.append(table(["#", "Time", "Actor", "Action", "Detail", "Hash"], rows));
  }
  wrap.append(auditCard);
  return wrap;
}

function renderDeployTab(): HTMLElement {
  const wrap = h("div", { class: "tab-body" });
  wrap.append(
    h(
      "div",
      { class: "hint" },
      "One service image, two deployment shapes. The profile below is generated by the same Python service; switch between SaaS and On-Premise to compare how tenancy, identity, model routing, intel sync and egress change while the image and health contract stay the same.",
    ),
  );
  const toggle = h(
    "div",
    { class: "toggle-row" },
    ...["saas", "on-prem"].map((mode) =>
      h(
        "button",
        {
          class: app.deployMode === mode ? "primary" : "",
          onclick: () => {
            app.deployMode = mode;
            loadProfile();
          },
        },
        mode === "saas" ? "SaaS (multi-tenant)" : "On-premise (single tenant)",
      ),
    ),
  );
  wrap.append(toggle);
  if (!app.profile) {
    wrap.append(h("p", { class: "muted" }, "Loading deployment profile..."));
    return wrap;
  }
  const profile = app.profile;
  if (profile.error) {
    wrap.append(h("div", { class: "errors" }, String(profile.error)));
    return wrap;
  }
  const rows: Child[][] = [];
  const push = (label: string, value: unknown) => rows.push([h("strong", {}, label), typeof value === "string" ? value : JSON.stringify(value)]);
  if (profile.tenancy) {
    const tenancy = profile.tenancy as Record<string, unknown>;
    push("Tenancy shape", String(tenancy.shape));
    push("Tenant isolation", String(tenancy.isolation));
  }
  push("Image", String(profile.image));
  push("Health contract", String(profile.health));
  push("Identity", profile.auth as Record<string, unknown>);
  push("Model route", profile.model as Record<string, unknown>);
  push("Intel sync", profile.intel as Record<string, unknown>);
  push("Storage", profile.storage as Record<string, unknown>);
  push("Telemetry", profile.telemetry as Record<string, unknown>);
  push("Egress", profile.egress);
  wrap.append(card(`Deployment profile: ${app.deployMode}`, table(["Setting", "Value"], rows), h("h4", {}, "Generated profile JSON"), h("pre", { class: "code" }, JSON.stringify(profile, null, 2))));
  return wrap;
}

function renderEvalTab(): HTMLElement {
  const wrap = h("div", { class: "tab-body" });
  wrap.append(
    h(
      "div",
      { class: "hint" },
      "Offline regression gate: guardrail quarantine, tenant ranking, role matrix, config rules, reply verifier, tenant isolation and the approval flow all run in code with no model call. The same report is compared with a frozen copy in the tests.",
    ),
    h("button", { class: "primary", disabled: app.busy, onclick: () => runEval() }, app.busy ? "Running..." : "Run eval"),
  );
  if (app.evalReport) {
    const report = app.evalReport;
    wrap.append(
      card(
        "Eval result",
        h(
          "div",
          { class: "run-head" },
          badge(`gate: ${report.gate}`, report.gate === "pass" ? "ok" : "denied"),
          h("strong", {}, `${report.passed}/${report.total} cases passed`),
          report.failed ? badge(`${report.failed} failed`, "denied") : null,
        ),
      ),
    );
    const rows = report.cases.map((item) => [h("code", {}, item.id), badge(item.passed ? "pass" : "fail", item.passed ? "ok" : "denied")]);
    wrap.append(card("Cases", table(["Case", "Result"], rows)));
  }
  return wrap;
}

function render(): void {
  const root = document.getElementById("app");
  if (!root || !app.meta) return;
  root.textContent = "";
  const shell = h("div", { class: "shell" });
  shell.append(renderHeader());
  shell.append(h("div", { class: "notice" }, app.meta.notice));
  const nav = h(
    "nav",
    { class: "tabs" },
    ...TABS.map(([id, label]) =>
      h("button", { class: app.tab === id ? "tab active" : "tab", onclick: () => {
        app.tab = id;
        if (id === "deploy" && !app.profile) {
          render();
          loadProfile();
          return;
        }
        render();
      } }, label),
    ),
  );
  shell.append(nav);
  if (app.message) shell.append(h("div", { class: "message" }, app.message));
  if (!app.state) {
    shell.append(h("p", { class: "muted" }, "Loading tenant state..."));
  } else if (app.tab === "run") {
    shell.append(renderRunTab());
  } else if (app.tab === "configure") {
    shell.append(renderWizardTab());
  } else if (app.tab === "permissions") {
    shell.append(renderPermissionsTab());
  } else if (app.tab === "deploy") {
    shell.append(renderDeployTab());
  } else {
    shell.append(renderEvalTab());
  }
  shell.append(
    h(
      "footer",
      {},
      "Independent portfolio demo on synthetic data. Not affiliated with any vendor; tenants, assets, indicators and approvals are invented.",
    ),
  );
  root.append(shell);
}

async function boot(): Promise<void> {
  try {
    app.meta = await api("/api/meta");
    app.tenant = app.meta!.defaults.tenant;
    app.role = app.meta!.defaults.role;
    app.actor = app.meta!.defaults.actor;
    const other = app.meta!.tenants.find((t) => t.id !== app.tenant);
    if (other) app.probeTarget = other.id;
    await loadState();
  } catch (err) {
    app.message = `Could not start: ${(err as Error).message}`;
  }
  render();
}

boot();
