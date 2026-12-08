import { formatReport, runEval } from './eval';

const r = runEval();
console.log(formatReport(r));
process.exit(r.gatePassed ? 0 : 1);
