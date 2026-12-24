import type { Verdict } from 'money-flow-breaker';

export const LOOK: Record<Verdict, string> = {
  fine: 'bg-emerald-50 text-emerald-900 border-emerald-200',
  twice: 'bg-red-700 text-white border-red-700',
  lost: 'bg-orange-200 text-orange-950 border-orange-300',
  'false "done"': 'bg-fuchsia-200 text-fuchsia-950 border-fuchsia-300',
  stuck: 'bg-amber-200 text-amber-950 border-amber-300',
  'asks a person': 'bg-sky-100 text-sky-950 border-sky-300',
};
export const MEANING: Record<Verdict, string> = {
  fine: 'everything agrees at the end',
  twice: 'money moved, or an account opened, twice',
  lost: 'money that one side does not know about',
  'false "done"': 'the student reads "done" and it is not',
  stuck: 'nothing more happens and nobody was asked',
  'asks a person': 'the run stops safely with a named question',
};
