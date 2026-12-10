// Assumed list prices in USD per million tokens (input, output). Edit to match your contract.
export const PRICES = { "gpt-4o-mini": [0.15, 0.6], "gpt-4o": [2.5, 10] } as const;

export interface Cost { inputTokens: number; outputTokens: number; measured: boolean; rows: { model: string; perBoard: number; per1000: number }[] }

const estimate = (s: string) => Math.ceil(s.length / 4);

export function costPerBoard(input: string, lineCount: number, reply?: { text: string; inputTokens?: number; outputTokens?: number }): Cost {
  const measured = Boolean(reply?.inputTokens && reply.outputTokens);
  const inputTokens = reply?.inputTokens || estimate(input);
  const outputTokens = reply?.outputTokens || (reply ? estimate(reply.text) : lineCount * 16);
  const rows = Object.entries(PRICES).map(([model, [i, o]]) => {
    const perBoard = (inputTokens * i + outputTokens * o) / 1e6;
    return { model, perBoard, per1000: perBoard * 1000 };
  });
  return { inputTokens, outputTokens, measured, rows };
}
