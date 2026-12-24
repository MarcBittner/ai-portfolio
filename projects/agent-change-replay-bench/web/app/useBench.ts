'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BenchClient } from '../bench/client';
import { type Answers, type Judgement, judge } from '../bench/judge';
import { agentBrief } from '../bench/notes';
import { recordedReply } from '../bench/recorded';
import type { RuleName, Shop } from '../bench/rules';
import type { BenchSeen } from '../bench/run';
import { FILE_ORDER, type Files, TESTS, firstRound, sampleContracts, sampleProducts } from '../bench/sample';
import { parseContracts, parseProducts } from '../bench/tables';

export interface Round { n: number; by: string; note: string; files: Files; before: string[]; result: string }
export interface Tables { products: string; contracts: string }
interface Saved { rounds: Round[]; at: number; answers: Answers; tables: Tables }

const START: Answers = { lastDay: 'yes', calendar: 'store', higherContract: 'open' };
const SAMPLE_TABLES: Tables = { products: sampleProducts, contracts: sampleContracts };
const FIRST: Round = { n: 1, by: 'Agent', note: 'Finished. Contract prices show on the product page and all 5 tests pass.', files: firstRound, before: [], result: '' };
const KEY = 'agent-change-replay-bench';
const MODEL_MS = 75_000;

export const readTables = (t: Tables): Shop => {
  const products = parseProducts(t.products);
  return { products, contracts: parseContracts(t.contracts, products) };
};
const say = (e: unknown) => (e instanceof Error ? e.message : String(e));
export const findingKeys = (j: Judgement) => j.findings.map((f) => `${f.cause}|${f.file}|${f.look}`);
export const summary = (j: Judgement) => (j.status === 'broken' ? 'does not load' : j.status === 'send-back' ? `${j.findings.length} ${j.findings.length === 1 ? 'defect' : 'defects'}` : j.status === 'ask-client' ? 'client to decide' : 'ready to merge');

function restore(): Saved | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? 'null') as Saved | null;
    if (!saved?.rounds[saved.at] || !FILE_ORDER.every((f) => typeof saved.rounds[saved.at]!.files[f] === 'string')) return null;
    readTables(saved.tables);
    return saved;
  } catch { return null; }
}

async function askModel(files: Files, brief: string): Promise<{ files: Files; by: string } | { refused: string }> {
  try {
    const { [TESTS]: _tests, ...editable } = files;
    const reply = await fetch('/api/revise', {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ files: editable, brief }), signal: AbortSignal.timeout(MODEL_MS),
    });
    const body = await reply.json();
    if (!reply.ok) return { refused: typeof body.detail === 'string' ? body.detail : 'The model’s reply could not be used.' };
    return { files: { ...files, ...body.files }, by: body.source };
  } catch { return { refused: 'The model did not answer.' }; }
}

export function useBench() {
  const [rounds, setRounds] = useState<Round[]>([FIRST]);
  const [at, setAt] = useState(0);
  const [answers, setAnswers] = useState<Answers>(START);
  const [tables, setTables] = useState<Tables>(SAMPLE_TABLES);
  const [seen, setSeen] = useState<{ bench: BenchSeen; shop: Shop } | null>(null);
  const [busy, setBusy] = useState<string | null>('Starting');
  const [error, setError] = useState<string | null>(null);
  const [hasModel, setHasModel] = useState(false);
  const client = useRef<BenchClient | null>(null);
  const turn = useRef(0);

  const replay = useCallback(async (files: Files, shop: Shop, lead = '') => {
    client.current ??= new BenchClient();
    return client.current.run(files, shop, (text) => setBusy(lead ? `${lead} ${text}` : text));
  }, []);

  /** Only the newest action may write to the screen: a reset during a slow model call must win. */
  const act = useCallback(async (work: (current: () => boolean) => Promise<void>) => {
    turn.current += 1;
    const mine = turn.current;
    const current = () => turn.current === mine;
    setError(null);
    setBusy('Working');
    try { await work(current); } catch (e) { if (current()) setError(say(e)); } finally { if (current()) setBusy(null); }
  }, []);

  const show = useCallback((nextRounds: Round[], index: number, bench: BenchSeen, shop: Shop, by: Answers) => {
    const result = summary(judge(bench, shop, by));
    setRounds(nextRounds.map((r, i) => (i === index ? { ...r, result } : r)));
    setAt(index);
    setSeen({ bench, shop });
  }, []);

  useEffect(() => {
    const saved = restore();
    const from = saved ?? { rounds: [FIRST], at: 0, answers: START, tables: SAMPLE_TABLES };
    if (saved) { setRounds(saved.rounds); setAt(saved.at); setAnswers(saved.answers); setTables(saved.tables); }
    fetch('/health').then((r) => r.json()).then((h) => setHasModel(h.model === true)).catch(() => undefined);
    void act(async (current) => {
      const shop = readTables(from.tables);
      const bench = await replay(from.rounds[from.at]!.files, shop);
      if (current()) show(from.rounds, from.at, bench, shop, from.answers);
    });
    return () => { client.current?.close(); client.current = null; };
  }, [act, replay, show]);

  useEffect(() => {
    if (!seen) return;
    try { sessionStorage.setItem(KEY, JSON.stringify({ rounds, at, answers, tables } satisfies Saved)); } catch { /* A full or blocked store only costs the reload. */ }
  }, [seen, rounds, at, answers, tables]);

  const judged = useMemo(() => (seen ? judge(seen.bench, seen.shop, answers) : null), [seen, answers]);
  const round = rounds[at]!;

  const add = (by: string, note: string, files: Files): Round[] =>
    [...rounds, { n: rounds.length + 1, by, note, files, before: judged ? findingKeys(judged) : [], result: '' }];

  return {
    rounds, at, round, answers, tables, judged, busy, error, hasModel, shop: seen?.shop ?? null,

    answer: (rule: RuleName, value: string) => {
      const next = { ...answers, [rule]: value } as Answers;
      setAnswers(next);
      if (seen) setRounds(rounds.map((r, i) => (i === at ? { ...r, result: summary(judge(seen.bench, seen.shop, next)) } : r)));
    },

    sendBack: () => act(async (current) => {
      if (!judged || !seen) return;
      const { shop } = seen;
      let lead = '';
      if (hasModel) {
        setBusy('The model is rewriting the files. This can take a minute.');
        const reply = await askModel(round.files, agentBrief(judged, answers));
        if (!current()) return;
        if ('refused' in reply) lead = `${reply.refused} `;
        else {
          let bench: BenchSeen | null = null;
          try { bench = await replay(reply.files, shop, 'Checking the model’s reply.'); } catch { lead = 'The model’s reply never finished running and was put aside. '; }
          if (!current()) return;
          if (bench) {
            const next = judge(bench, shop, answers);
            if (next.status !== 'broken' && next.passed > judged.passed && next.agentTests.passed >= judged.agentTests.passed) {
              show(add(`Agent (${reply.by})`, `Written by the model. ${next.passed} of ${next.total} checks pass, before it was ${judged.passed}.`, reply.files), rounds.length, bench, shop, answers);
              return;
            }
            lead = `The model’s reply was put aside: it ${next.status === 'broken' ? 'does not load' : `passes ${next.passed} of ${next.total} checks, no more than before`}. `;
          }
        }
      }
      const reply = recordedReply(round.files, judged, answers);
      const bench = await replay(reply.files, shop);
      if (current()) show(add('Agent (recorded reply)', lead + reply.note, reply.files), rounds.length, bench, shop, answers);
    }),

    runEdit: (files: Files) => act(async (current) => {
      const shop = readTables(tables);
      const bench = await replay(files, shop);
      const changed = FILE_ORDER.filter((f) => files[f] !== round.files[f]);
      if (!current()) return;
      if (changed.length) show(add('You', `Edited ${changed.join(', ')}.`, files), rounds.length, bench, shop, answers);
      else show(rounds, at, bench, shop, answers);
    }),

    open: (index: number) => act(async (current) => {
      const shop = readTables(tables);
      const bench = await replay(rounds[index]!.files, shop);
      if (current()) show(rounds, index, bench, shop, answers);
    }),

    /** Throws when a table cannot be read, so the form can show the line. */
    useTables: (next: Tables) => {
      const shop = readTables(next);
      setTables(next);
      void act(async (current) => {
        const bench = await replay(round.files, shop);
        if (current()) show(rounds, at, bench, shop, answers);
      });
    },

    reset: () => {
      sessionStorage.removeItem(KEY);
      setAnswers(START);
      setTables(SAMPLE_TABLES);
      void act(async (current) => {
        const shop = readTables(SAMPLE_TABLES);
        const bench = await replay(firstRound, shop);
        if (current()) show([FIRST], 0, bench, shop, START);
      });
    },
  };
}
export type Bench = ReturnType<typeof useBench>;
