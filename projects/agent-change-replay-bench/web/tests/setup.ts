import { expect } from 'vitest';
import { type Answers, type Judgement, judge } from '../bench/judge';
import type { Php } from '../bench/php';
import { recordedReply } from '../bench/recorded';
import type { Shop } from '../bench/rules';
import { runBench } from '../bench/run';
import { type Files, firstRound, sampleContracts, sampleProducts } from '../bench/sample';
import { parseContracts, parseProducts } from '../bench/tables';
import { nodePhp } from './node-php';

const products = parseProducts(sampleProducts);
export const shop: Shop = { products, contracts: parseContracts(sampleContracts, products) };
export const START: Answers = { lastDay: 'yes', calendar: 'store', higherContract: 'open' };

let started: Promise<Php> | undefined;
export const php = () => (started ??= nodePhp());

export const check = async (files: Files, answers: Answers = START, on = shop) => judge(await runBench(files, on, await php()), on, answers);
export const causes = (j: Judgement) => j.findings.map((f) => f.cause);
export const swap = (files: Files, path: string, from: string, to: string): Files => {
  expect(files[path]).toContain(from);
  return { ...files, [path]: files[path]!.replace(from, to) };
};

export async function settle(answers: Answers, on = shop) {
  let files = firstRound;
  let j = await check(files, answers, on);
  const rounds = [j];
  while (j.status === 'send-back' && rounds.length < 6) {
    files = recordedReply(files, j, answers).files;
    j = await check(files, answers, on);
    rounds.push(j);
  }
  return { files, rounds, last: j };
}
