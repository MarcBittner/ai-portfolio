import type { Blocker } from "./types";

export const DAYS_LEFT = 5;

export const IMPORT_BLOCKER = "double-post";

export const BLOCKERS: Blocker[] = [
  {
    id: IMPORT_BLOCKER,
    title: "Bank feed posts some transactions twice",
    engineer: "Bank feeds engineer",
    waitingOn: "a decision",
    hoursWaiting: 14,
    firms: 212,
    yourHours: 0.5,
    story: "When the bank feed provider times out, it sends the same batch again while the first one is still being saved. Cash balances come out too high and bookkeepers cannot reconcile.",
    ask: "Patch it quickly, or change how transactions are keyed?",
    options: [
      { id: "cleanup", name: "Nightly script that deletes duplicates", days: 0.5, risk: "high", riskNote: "Books are wrong until the script runs, and it can delete two real payments of the same amount.", debtDays: 3 },
      { id: "check-first", name: "Look for the transaction before saving it", days: 1, risk: "high", riskNote: "Two deliveries at the same moment both find nothing and both save. Run the retry test.", debtDays: 2 },
      { id: "unique-key", name: "Unique key on bank transaction id, skip repeats", days: 2, risk: "low", riskNote: "Needs a migration that first removes existing duplicates.", debtDays: 0 },
    ],
    behind: [
      { task: "Auto-match bank lines to bills", engineer: "Reconciliation engineer", days: 2 },
      { task: "Close checklist: cash is verified", engineer: "Reports engineer", days: 1 },
    ],
  },
  {
    id: "closed-period",
    title: "AI categoriser can write into a closed month",
    engineer: "AI categorisation engineer",
    waitingOn: "a product answer",
    hoursWaiting: 9,
    firms: 140,
    yourHours: 0.5,
    story: "A rule change re-categorises old transactions, including ones in months a bookkeeper has already closed and reported to the client.",
    ask: "Product has not said what should happen. You can set the rule for this release.",
    options: [
      { id: "refuse", name: "Refuse the write and list what was skipped", days: 1, risk: "low", riskNote: "Bookkeepers reopen the month by hand when they want the change.", debtDays: 0 },
      { id: "adjust", name: "Post an adjusting entry in the open month", days: 4, risk: "medium", riskNote: "Better for accountants, but new ledger logic in close week.", debtDays: 0 },
    ],
    behind: [{ task: "Bulk re-categorise for new firms", engineer: "AI categorisation engineer", days: 2 }],
  },
  {
    id: "slow-reconcile",
    title: "Reconciliation screen times out on large clients",
    engineer: "Reconciliation engineer",
    waitingOn: "a code review",
    hoursWaiting: 26,
    firms: 37,
    yourHours: 1,
    story: "Clients with more than 20,000 bank lines in a month never finish loading. The fix has sat in review since yesterday morning.",
    ask: "Review it yourself today, or wait for a second senior reviewer?",
    options: [
      { id: "review-now", name: "You review today; merge the index and paging", days: 1, risk: "low", riskNote: "Takes an hour of your day.", debtDays: 0 },
      { id: "cache", name: "Cache the screen for an hour", days: 0.5, risk: "medium", riskNote: "A bookkeeper can see matches that are an hour old.", debtDays: 2 },
    ],
    behind: [{ task: "Saved filters on reconciliation", engineer: "Reconciliation engineer", days: 1.5 }],
  },
  {
    id: "export-access",
    title: "Month-end report export fails after database change",
    engineer: "Reports engineer",
    waitingOn: "production access",
    hoursWaiting: 5,
    firms: 88,
    yourHours: 0.25,
    story: "The export reads a column that was renamed. The engineer cannot see production data to confirm the fix on a real client file.",
    ask: "Grant read access to a masked copy, or ship on test data.",
    options: [
      { id: "masked", name: "Read access to a masked copy, then ship", days: 1, risk: "low", riskNote: "Access expires after 24 hours.", debtDays: 0 },
      { id: "blind", name: "Ship on test data and watch errors", days: 0.5, risk: "medium", riskNote: "A wrong total would reach a client report.", debtDays: 1 },
    ],
    behind: [{ task: "Send reports to clients on close", engineer: "Reports engineer", days: 2 }],
  },
  {
    id: "sync-limit",
    title: "Accounting platform sync hits its rate limit",
    engineer: "Platform engineer",
    waitingOn: "a vendor",
    hoursWaiting: 31,
    firms: 61,
    yourHours: 1,
    story: "Large firms sync hundreds of clients at once and the accounting platform starts refusing calls. A higher limit was requested and there is no answer.",
    ask: "Keep waiting for the higher limit, or queue the calls ourselves?",
    options: [
      { id: "queue", name: "Queue calls per firm and back off", days: 2.5, risk: "low", riskNote: "Sync takes longer for the largest firms.", debtDays: 0 },
      { id: "wait", name: "Keep waiting for the vendor", days: 6, risk: "medium", riskNote: "No date from the vendor.", debtDays: 0 },
    ],
    behind: [{ task: "Onboard two large firms", engineer: "Platform engineer", days: 1 }],
  },
];
