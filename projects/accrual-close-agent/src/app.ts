import { randomUUID } from "node:crypto";
import { join } from "node:path";
import express, { type Request, type Response } from "express";
import { ACCOUNTS, TEAMS } from "./data";
import { matchVendor, reversals, runClose, trueUps, usd, variance, type Books } from "./engine";
import { commentary, gatewayModel, propose, type Model } from "./language";
import type { Effect, Entry, Policy, TeamId, View } from "./types";

interface Workspace extends Books {
  ran: boolean;
  november: Entry[];
  log: string[];
}

interface Visitor { seen: number; modelCalls: number; teams: Partial<Record<TeamId, Workspace>> }

const MAX_VISITORS = 200;
const MAX_MODEL_CALLS = 30;

const fresh = (team: TeamId): Workspace => ({ period: "2026-11", policy: structuredClone(TEAMS[team].policy), rules: [], answers: {}, ran: false, november: [], log: [] });

function view(id: TeamId, w: Workspace): View {
  const team = TEAMS[id];
  const result = w.ran ? runClose(team, w) : { tasks: [], entries: [] };
  const carried: Entry[] = w.period === "2026-12" && w.ran
    ? [...reversals(w.november, "2026-12"), ...w.november.filter((e) => e.kind === "prepaid").map((e) => amortization(id, e))]
    : [];
  return {
    team: id, teamName: team.name, teamBlurb: team.blurb, period: w.period, ran: w.ran, policy: w.policy,
    vendors: team.vendors.map((v) => ({ id: v.id, name: v.name })),
    txns: team.txns[w.period].map((t) => ({ ...t, vendor: matchVendor(team, t.rawName, w.rules)?.name ?? null })),
    tasks: result.tasks.map((t) => ({ ...t, answered: !!w.answers[t.id] })),
    entries: [...carried, ...result.entries],
    rules: w.rules,
    variance: w.ran ? variance(team, w.period, result.tasks, [...carried, ...result.entries]) : [],
    trueUps: w.period === "2026-12" ? trueUps(team, w.november, w.rules) : [],
    log: w.log,
  };
}

function amortization(team: TeamId, e: Entry): Entry {
  const vendor = TEAMS[team].vendors.find((v) => v.id === e.vendorId)!;
  const month = Math.round(e.lines[0].debitCents / 11);
  return {
    id: `2026-12:${e.vendorId}:amortization`, period: "2026-12", vendorId: e.vendorId, kind: "prepaid", by: "agent",
    memo: `${vendor.name}: December's twelfth of the annual bill`,
    lines: [{ account: vendor.account, debitCents: month, creditCents: 0 }, { account: "1400", debitCents: 0, creditCents: month }],
  };
}

export function createApp(model: Model = gatewayModel) {
  const app = express();
  const visitors = new Map<string, Visitor>();
  app.disable("x-powered-by");
  app.use(express.json({ limit: "8kb" }));
  app.get("/health", (_req, res) => void res.json({ ok: true }));
  app.use(express.static(join(__dirname, "..", "..", "public")));

  const api = express.Router();

  function session(req: Request, res: Response) {
    let id = /(?:^|;\s*)visitor=([0-9a-f-]{36})/.exec(req.headers.cookie ?? "")?.[1] ?? "";
    let v = visitors.get(id);
    if (!v) {
      id = id || randomUUID();
      if (visitors.size >= MAX_VISITORS) {
        const oldest = [...visitors].sort((a, b) => a[1].seen - b[1].seen)[0];
        visitors.delete(oldest[0]);
      }
      v = { seen: 0, modelCalls: 0, teams: {} };
      visitors.set(id, v);
      res.setHeader("Set-Cookie", `visitor=${id}; Path=/; HttpOnly; SameSite=Lax; Max-Age=21600`);
    }
    v.seen = Date.now();
    const name = String(req.body?.team ?? req.query.team ?? "harbor");
    const team: TeamId = name === "cedar" ? "cedar" : "harbor";
    const w = (v.teams[team] ??= fresh(team));
    const visitorModel: Model = async (s, p) => (v.modelCalls++ < MAX_MODEL_CALLS ? model(s, p, id) : null);
    return { v, team, w, visitorModel, id };
  }

  const refuse = (res: Response, message: string) => void res.status(409).json({ error: message });

  api.use((_req, res, next) => {
    res.setHeader("Cache-Control", "private, no-store");
    next();
  });

  api.get("/view", (req, res) => {
    const { team, w } = session(req, res);
    res.json(view(team, w));
  });

  api.post("/run", (req, res) => {
    const { team, w } = session(req, res);
    w.ran = true;
    const { tasks, entries } = runClose(TEAMS[team], w);
    w.log.unshift(`${w.period}: agent ran the close, posted ${entries.length} entries, left ${tasks.filter((t) => t.status === "waiting").length} questions`);
    res.json(view(team, w));
  });

  api.post("/answer", (req, res) => {
    const { team, w } = session(req, res);
    const { taskId, optionId, amount, remember } = req.body ?? {};
    const task = w.ran ? runClose(TEAMS[team], w).tasks.find((t) => t.id === taskId) : undefined;
    if (!task || task.status !== "waiting" || !task.options) return refuse(res, "That question is no longer open.");
    let effect: Effect | undefined = task.options.find((o) => o.id === optionId)?.effect;
    let label = task.options.find((o) => o.id === optionId)?.label;
    if (optionId === "amount" && task.allowAmount) {
      const cents = Math.round(Number(amount) * 100);
      if (!Number.isFinite(cents) || cents <= 0 || cents > 100_000_000) return refuse(res, "Enter an amount between 1 cent and 1,000,000 dollars.");
      effect = { type: "accrue", cents };
      label = `Accrue ${usd(cents)}`;
    }
    if (!effect) return refuse(res, "Pick one of the answers.");
    const topic = task.id.startsWith("dup:") ? "duplicate" : task.id.startsWith("name:") ? "alias" : task.id.startsWith("prepaid:") ? "annual" : "accrual";
    w.answers[task.id] = { vendorId: task.vendorId, topic, effect, by: "person" };
    const vendor = TEAMS[team].vendors.find((v) => v.id === task.vendorId);
    if (effect.type === "alias" || (remember && effect.type !== "newVendor" && vendor)) {
      const rawName = effect.type === "alias" ? task.evidence[0].rawName.toLowerCase().replace(/\s+\d+$|#\d+/g, "").replace(/[.,]/g, "").trim() : undefined;
      const text =
        effect.type === "alias" ? `"${task.evidence[0].rawName}" is ${vendor!.name}`
        : effect.type === "accrue" ? `Accrue ${vendor!.name} each month without asking, at that month's estimate`
        : effect.type === "skip" ? `Do not accrue ${vendor!.name}`
        : effect.type === "duplicate" ? `Two ${vendor!.name} bills of one amount in a month are one bill`
        : effect.type === "keepBoth" ? `${vendor!.name} can send two real bills of one amount`
        : effect.type === "prepaid" ? `Spread ${vendor!.name} annual bills`
        : `Expense ${vendor!.name} annual bills when billed`;
      w.rules = w.rules.filter((r) => !(r.topic === topic && r.vendorId === task.vendorId && r.rawName === rawName));
      w.rules.push({ id: randomUUID().slice(0, 8), text, topic, vendorId: task.vendorId, rawName, effect, from: w.period });
    }
    w.log.unshift(`${w.period}: a person answered "${task.title}": ${label}${remember ? " (remembered)" : ""}`);
    res.json(view(team, w));
  });

  api.post("/reopen", (req, res) => {
    const { team, w } = session(req, res);
    const answer = w.answers[String(req.body?.taskId)];
    if (!answer) return refuse(res, "Only a person's answer can be reopened.");
    delete w.answers[String(req.body.taskId)];
    w.rules = w.rules.filter((r) => !(r.from === w.period && r.topic === answer.topic && r.vendorId === answer.vendorId));
    w.log.unshift(`${w.period}: a person reopened a question; its entry was withdrawn`);
    res.json(view(team, w));
  });

  api.post("/forget", (req, res) => {
    const { team, w } = session(req, res);
    const rule = w.rules.find((r) => r.id === req.body?.ruleId);
    if (!rule) return refuse(res, "No such rule.");
    w.rules = w.rules.filter((r) => r !== rule);
    if (rule.topic === "alias") for (const [key, a] of Object.entries(w.answers)) if (a.topic === "alias" && a.vendorId === rule.vendorId) delete w.answers[key];
    w.log.unshift(`${w.period}: removed the rule: ${rule.text}`);
    res.json(view(team, w));
  });

  api.post("/propose", async (req, res) => {
    const { team, visitorModel, id } = session(req, res);
    const text = String(req.body?.text ?? "").trim().slice(0, 200);
    if (!text) return refuse(res, "Write an instruction first.");
    res.json(await propose(TEAMS[team], text, visitorModel, id));
  });

  api.post("/policy", (req, res) => {
    const { team, w } = session(req, res);
    const c = (req.body?.changes ?? {}) as Partial<Policy>;
    const next: Policy = { ...w.policy };
    if (typeof c.limitCents === "number" && c.limitCents >= 0 && c.limitCents <= 100_000_000) next.limitCents = Math.round(c.limitCents);
    if (typeof c.tolerancePct === "number" && c.tolerancePct >= 0 && c.tolerancePct <= 100) next.tolerancePct = c.tolerancePct;
    if (typeof c.annualAsPrepaid === "boolean") next.annualAsPrepaid = c.annualAsPrepaid;
    if (Array.isArray(c.alwaysAsk)) {
      const known = c.alwaysAsk.filter((a) => TEAMS[team].vendors.some((v) => v.id === a));
      next.alwaysAsk = req.body?.replaceList ? known : [...new Set([...next.alwaysAsk, ...known])];
    }
    w.policy = next;
    w.log.unshift(`${w.period}: team policy changed: limit ${usd(next.limitCents)}, steady within ${next.tolerancePct}%, ${next.alwaysAsk.length} vendors always asked`);
    res.json(view(team, w));
  });

  api.post("/next-month", (req, res) => {
    const { team, w } = session(req, res);
    if (w.period !== "2026-11" || !w.ran) return refuse(res, "Run the November close first.");
    const { tasks, entries } = runClose(TEAMS[team], w);
    const open = tasks.filter((t) => t.status === "waiting").length;
    if (open) return refuse(res, `November cannot close with ${open} open question${open > 1 ? "s" : ""}.`);
    w.november = entries;
    w.period = "2026-12";
    w.ran = false;
    w.log.unshift("2026-11: closed. December's records are in");
    res.json(view(team, w));
  });

  api.get("/commentary", (req, res) => {
    const { team, w } = session(req, res);
    if (!w.ran) return refuse(res, "Run the close first.");
    res.json({ text: commentary(w.period, view(team, w).variance) });
  });

  api.get("/journal-export", (req, res) => {
    const { team, w } = session(req, res);
    const money = (c: number) => (c / 100).toFixed(2);
    const rows = view(team, w).entries.flatMap((e) =>
      e.lines.map((l) => [e.id, e.period, l.account, ACCOUNTS[l.account], money(l.debitCents), money(l.creditCents), e.memo, e.by].map((c) => `"${String(c).replace(/"/g, '""')}"`).join(",")),
    );
    res.setHeader("Content-Type", "text/csv; charset=utf-8");
    res.setHeader("Content-Disposition", `attachment; filename="journal-${team}-${w.period}.csv"`);
    res.send(["entry,period,account,account_name,debit,credit,memo,posted_by", ...rows].join("\n") + "\n");
  });

  api.post("/reset", (req, res) => {
    const { v, team } = session(req, res);
    v.teams[team] = fresh(team);
    res.json(view(team, v.teams[team]!));
  });

  app.use("/api", api);
  return app;
}
