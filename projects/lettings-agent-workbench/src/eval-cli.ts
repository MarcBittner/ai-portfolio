import { evaluate } from "./evals.ts";

const report = await evaluate("v1");
console.log(`v1: ${report.correct}/${report.total} correct, ${report.unsafe} unsafe`);
if (!report.ship) process.exit(1);
