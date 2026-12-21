export const PEOPLE = {
  alex: { name: "Alex (requester)", role: "employee" },
  mia: { name: "Mia (line manager)", role: "manager" },
  raj: { name: "Raj (finance)", role: "finance" },
  dana: { name: "Dana (director)", role: "director" },
};

const base = (fields) => [
  { id: "in", type: "start", wires: [["check"]] },
  { id: "check", type: "validate", required: fields, wires: [["route"]] },
];

export const FLOWS = {
  expense: {
    id: "expense",
    name: "Expense approval",
    form: [
      { name: "title", label: "What is it for", type: "text", sample: "Conference travel" },
      { name: "amount", label: "Amount (USD)", type: "number", sample: 1800 },
    ],
    nodes: [
      ...base(["title", "amount"]),
      { id: "route", type: "switch", field: "amount", rules: [{ lte: 500 }, { lte: 2500 }, { gt: 2500 }], wires: [["auto"], ["mgr"], ["fin"]] },
      { id: "auto", type: "sp-item", list: "expenses", status: "auto-approved", wires: [["done-auto"]] },
      { id: "done-auto", type: "end", outcome: "auto-approved" },
      { id: "mgr", type: "teams-post", channel: "managers", text: "Approval needed: {{title}} for ${{amount}} from {{requester}}", wires: [["mgr-ok"]] },
      { id: "mgr-ok", type: "approval", role: "manager", remindAfterH: 24, escalateAfterH: 48, escalateTo: "director", wires: [["rec"], ["rej"]] },
      { id: "fin", type: "teams-post", channel: "finance", text: "Finance approval needed: {{title}} for ${{amount}} from {{requester}}", wires: [["fin-ok"]] },
      { id: "fin-ok", type: "approval", role: "finance", remindAfterH: 24, escalateAfterH: 72, escalateTo: "director", wires: [["rec"], ["rej"]] },
      { id: "rec", type: "sp-item", list: "expenses", status: "approved", wires: [["done-ok"]] },
      { id: "done-ok", type: "end", outcome: "approved" },
      { id: "rej", type: "teams-post", channel: "requests", text: "Declined: {{title}} for ${{amount}}", wires: [["done-no"]] },
      { id: "done-no", type: "end", outcome: "rejected" },
    ],
  },
  access: {
    id: "access",
    name: "System access request",
    form: [
      { name: "title", label: "System and level", type: "text", sample: "Billing admin" },
      { name: "amount", label: "Days needed", type: "number", sample: 14 },
    ],
    nodes: [
      ...base(["title", "amount"]),
      { id: "route", type: "switch", field: "amount", rules: [{ lte: 7 }, { gt: 7 }], wires: [["mgr"], ["dir"]] },
      { id: "mgr", type: "teams-post", channel: "managers", text: "Access request: {{title}} for {{amount}} days from {{requester}}", wires: [["mgr-ok"]] },
      { id: "mgr-ok", type: "approval", role: "manager", remindAfterH: 4, escalateAfterH: 8, escalateTo: "director", wires: [["rec"], ["rej"]] },
      { id: "dir", type: "teams-post", channel: "security", text: "Long access request: {{title}} for {{amount}} days from {{requester}}", wires: [["dir-ok"]] },
      { id: "dir-ok", type: "approval", role: "director", remindAfterH: 24, escalateAfterH: 96, escalateTo: "director", wires: [["rec"], ["rej"]] },
      { id: "rec", type: "sp-item", list: "access", status: "granted", wires: [["done-ok"]] },
      { id: "done-ok", type: "end", outcome: "approved" },
      { id: "rej", type: "teams-post", channel: "requests", text: "Access declined: {{title}}", wires: [["done-no"]] },
      { id: "done-no", type: "end", outcome: "rejected" },
    ],
  },
};
