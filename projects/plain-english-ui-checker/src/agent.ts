import { Page } from 'playwright';
import { closeBrowser, openPage, pageLines, refCss, shot, snapshot, stableCss } from './browser';
import { PlanCache, cacheKey } from './cache';
import { llmAvailable, llmChoose } from './llm';
import { Grounding, groundRules, nameScore, tokens } from './match';
import { describe, parseGoal } from './rules';
import { Action, CachedStep, El, Locator, Repair, Run, StepRecord, Tier } from './types';

export interface Deps {
  port: number;
  cache: PlanCache;
  visitor?: string;
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export function newRun(id: string, o: Omit<Run, 'id' | 'status' | 'steps' | 'repairs' | 'metrics' | 'cacheState' | 'plannerLabel' | 'note' | 'paused' | 'stop' | 'stepOnce' | 'shotData'>): Run {
  return { ...o, id, status: 'queued', steps: [], repairs: [], metrics: { perceptions: 0, decisions: 0, modelCalls: 0, ms: 0 }, cacheState: o.useCache ? 'miss' : 'off', plannerLabel: o.planner === 'llm' && llmAvailable() ? 'LLM via shared gateway' : 'offline rules', note: '', paused: false, stop: false, stepOnce: false, shotData: [] };
}

class Stop extends Error {}

async function gate(run: Run): Promise<void> {
  if (run.stop) throw new Stop();
  if (run.paused) {
    run.status = 'paused';
    while (run.paused && !run.stepOnce && !run.stop) await sleep(80);
    if (run.stop) throw new Stop();
    run.stepOnce = false;
    run.status = 'running';
  }
  if (run.delayMs) await sleep(run.delayMs);
}

async function ground(run: Run, deps: Deps, a: Action, els: El[]): Promise<Grounding> {
  run.metrics.decisions++;
  if (run.planner === 'llm' && llmAvailable()) {
    run.metrics.modelCalls++;
    const p = await llmChoose(a, els, deps.visitor ?? '');
    if (p.tier === 'fallback' || p.tier === 'offline') run.plannerLabel = `small fallback model (${p.tier}); ${p.label}`;
    else if (p.tier !== 'error' && p.tier !== 'limited') run.plannerLabel = `LLM via shared gateway (${p.tier})`;
    if (p.ref !== null) {
      const el = els.find((e) => e.ref === p.ref)!;
      return el.collapsed ? { kind: 'disclosure', el } : { kind: 'found', el, score: 1 };
    }
    run.note = `model gave no usable answer (${p.error ?? p.label}); rules grounder used for this step`;
    run.plannerLabel = 'offline rules (model answer rejected or unavailable)';
  }
  return groundRules(a.want, a.intent, a.context, els);
}

const locatorOf = (el: El): Locator => ({ role: el.role, name: el.name, context: el.context, css: stableCss(el), submit: el.submit });
const norm = (s: string) => tokens(s).join(' ');
const sameControl = (e: El, l: Locator) => e.role === l.role && norm(e.name) === norm(l.name) && e.context === l.context && e.submit === l.submit;
const locText = (l: Locator | null) => (l ? `${l.role} "${l.name}"${l.css ? ` (${l.css})` : ''}` : '-');

async function act(page: Page, a: Action, css: string): Promise<void> {
  const loc = page.locator(css);
  if (a.kind === 'fill') await loc.fill(a.value, { timeout: 2500 });
  else await loc.click({ timeout: 2500 });
  await page.waitForTimeout(40);
}

async function record(run: Run, page: Page, rec: Omit<StepRecord, 'i' | 'shot'>): Promise<void> {
  let s: number | null = null;
  if (run.shots) {
    try {
      run.shotData.push(await shot(page));
      s = run.shotData.length - 1;
    } catch {
      s = null;
    }
  }
  run.steps.push({ ...rec, i: run.steps.length, shot: s });
}

async function doAssert(run: Run, page: Page, a: Action, source: StepRecord['source'], t0: number): Promise<boolean> {
  const lines = await pageLines(page);
  const subj = tokens(a.subject);
  const hit = lines.find((l) => l.includes(a.value) && subj.every((w) => tokens(l).includes(w)));
  const near = subj.length ? lines.find((l) => subj.every((w) => tokens(l).includes(w))) : undefined;
  await record(run, page, {
    clause: a.clause,
    what: describe(a),
    source,
    ok: !!hit,
    note: hit ? `found "${hit}"` : `expected "${a.value}"${a.subject ? ` near "${a.subject}"` : ''}; page shows ${near ? `"${near}"` : 'no such line'}`,
    ms: Date.now() - t0,
  });
  return !!hit;
}

async function planFrom(run: Run, deps: Deps, page: Page, actions: Action[], from: number, out: CachedStep[], source: StepRecord['source']): Promise<boolean> {
  for (let i = from; i < actions.length; i++) {
    await gate(run);
    const a = actions[i];
    const t0 = Date.now();
    if (a.kind === 'assert') {
      const ok = await doAssert(run, page, a, source, t0);
      out.push({ action: a, locator: null });
      if (!ok) return false;
      continue;
    }
    let els = await snapshot(page);
    run.metrics.perceptions++;
    let g = await ground(run, deps, a, els);
    if (g.kind === 'disclosure') {
      await act(page, { ...a, kind: 'click', clause: a.clause }, refCss(g.el.ref));
      await record(run, page, { clause: a.clause, what: `open "${g.el.name}" (target not visible)`, source, ok: true, note: 'collapsed menu toggled to reveal the control', ms: Date.now() - t0 });
      out.push({ action: { ...a, kind: 'click', intent: g.el.name, context: '', want: 'button', clause: a.clause, value: '' }, locator: locatorOf(g.el), opener: true });
      els = await snapshot(page);
      run.metrics.perceptions++;
      g = await ground(run, deps, a, els);
    }
    if (g.kind !== 'found') {
      await record(run, page, { clause: a.clause, what: describe(a), source, ok: false, note: g.kind === 'none' ? g.why : 'control hidden behind a menu that did not reveal it', ms: Date.now() - t0 });
      return false;
    }
    try {
      await act(page, a, refCss(g.el.ref));
    } catch (e) {
      await record(run, page, { clause: a.clause, what: describe(a), source, ok: false, note: `action failed: ${String(e).split('\n')[0]}`, ms: Date.now() - t0 });
      return false;
    }
    out.push({ action: a, locator: locatorOf(g.el) });
    await record(run, page, { clause: a.clause, what: `${describe(a)} -> ${g.el.role} "${g.el.name}"`, source, ok: true, note: '', ms: Date.now() - t0 });
  }
  return true;
}

async function probe(page: Page, css: string): Promise<{ name: string } | null> {
  const loc = page.locator(css);
  if ((await loc.count()) !== 1 || !(await loc.isVisible())) return null;
  const name = await loc.evaluate((el: any) => (el.getAttribute('aria-label') || (el.labels && el.labels[0] ? el.labels[0].innerText : '') || el.innerText || el.placeholder || '').replace(/\s+/g, ' ').trim());
  return { name };
}

async function replay(run: Run, deps: Deps, page: Page, entry: { steps: CachedStep[] }, newSteps: CachedStep[]): Promise<boolean> {
  const actions = entry.steps.filter((s) => !s.opener).map((s) => s.action);
  for (let i = 0; i < entry.steps.length; i++) {
    await gate(run);
    const { action: a, locator: loc } = entry.steps[i];
    const t0 = Date.now();
    if (a.kind === 'assert') {
      const ok = await doAssert(run, page, a, 'cache', t0);
      newSteps.push({ action: a, locator: null });
      if (!ok) return false;
      continue;
    }
    let css: string | null = null;
    let source: StepRecord['source'] = 'cache';
    let note = '';
    let nowLoc: Locator | null = loc;
    const p = loc?.css ? await probe(page, loc.css) : null;
    const byName = loc && !loc.css ? (await snapshot(page)).filter((e) => !e.collapsed && sameControl(e, loc)) : [];
    if (byName.length) run.metrics.perceptions++;
    if (byName.length === 1) {
      css = refCss(byName[0].ref);
    } else if (p && loc && (nameScore(loc.name, p.name) >= 0.5 || tokens(loc.name).length === 0 || p.name === loc.name)) {
      css = loc.css;
    } else {
      if (p && loc) note = `cached selector now points at "${p.name}", not "${loc.name}"`;
      if (!run.heal) {
        await record(run, page, { clause: a.clause, what: `${describe(a)} (cached ${locText(loc)})`, source, ok: false, note: note || 'cached locator no longer matches anything on the page; healing is off', ms: Date.now() - t0 });
        return false;
      }
      const els = await snapshot(page);
      run.metrics.perceptions++;
      let tier: Tier | null = null;
      const same = els.find((e) => !e.collapsed && loc && sameControl(e, loc));
      let el: El | undefined;
      if (same) {
        el = same;
        tier = 'locator-drift';
      } else {
        const g = await ground(run, deps, a, els);
        if (g.kind === 'found') {
          el = g.el;
          tier = 'renamed';
        }
      }
      if (el && tier) {
        css = refCss(el.ref);
        nowLoc = locatorOf(el);
        source = 'healed';
        const r: Repair = { step: i, tier, variant: run.variant, was: locText(loc), now: locText(nowLoc) };
        run.repairs.push(r);
        note = `healed (${tier}): ${r.was} -> ${r.now}`;
      } else {
        const r: Repair = { step: i, tier: 'replanned', variant: run.variant, was: locText(loc), now: 'plan rebuilt from this step' };
        run.repairs.push(r);
        const tail: CachedStep[] = [];
        const from = entry.steps.slice(0, i).filter((s) => !s.opener).length;
        const ok = await planFrom(run, deps, page, actions, from, tail, 'healed');
        newSteps.push(...tail);
        r.now = `plan rebuilt from step ${i + 1}: ${tail.filter((t) => t.action.kind !== 'assert').length} control steps`;
        return ok;
      }
    }
    try {
      await act(page, a, css!);
    } catch (e) {
      await record(run, page, { clause: a.clause, what: describe(a), source, ok: false, note: `action failed: ${String(e).split('\n')[0]}`, ms: Date.now() - t0 });
      return false;
    }
    newSteps.push({ action: a, locator: nowLoc, opener: entry.steps[i].opener });
    await record(run, page, { clause: a.clause, what: `${describe(a)} -> ${locText(nowLoc)}`, source, ok: true, note, ms: Date.now() - t0 });
  }
  return true;
}

export async function execute(run: Run, deps: Deps): Promise<void> {
  const t0 = Date.now();
  run.status = 'running';
  let ctx: { close(): Promise<void> } | null = null;
  try {
    const actions = parseGoal(run.goal);
    const opened = await openPage(deps.port, run.variant);
    ctx = opened.ctx;
    const page = opened.page;
    const entry = run.useCache ? deps.cache.get(run.goal) : undefined;
    const fresh: CachedStep[] = [];
    let ok: boolean;
    if (entry) {
      run.cacheState = 'hit';
      ok = await replay(run, deps, page, entry, fresh);
    } else {
      ok = await planFrom(run, deps, page, actions, 0, fresh, 'plan');
    }
    if (ok && run.useCache) {
      const prev = entry ?? deps.cache.get(run.goal);
      deps.cache.put({
        key: cacheKey(run.goal),
        goal: run.goal,
        steps: fresh,
        recordedOn: entry ? entry.recordedOn : run.variant,
        hits: prev?.hits ?? 0,
        repairs: [...(prev?.repairs ?? []), ...run.repairs],
        updatedAt: new Date().toISOString(),
      });
      if (entry) deps.cache.hit(run.goal);
    }
    run.status = ok ? 'passed' : 'failed';
  } catch (e) {
    if (e instanceof Stop) run.status = 'stopped';
    else {
      run.status = 'failed';
      run.note = String((e as Error).message ?? e).split('\n')[0];
    }
  } finally {
    run.metrics.ms = Date.now() - t0;
    if (ctx) await ctx.close().catch(() => undefined);
    run.paused = false;
  }
}

export { closeBrowser };
