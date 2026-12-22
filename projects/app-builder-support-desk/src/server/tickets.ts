export interface TicketDef {
  id: string;
  subject: string;
  customer: string;
  app: string;
  kind: string;
  message: string;
  trace: { who: "builder" | "agent" | "tool"; text: string }[];
  file: string;
  broken: string;
  suggestedFix: string;
  rootCause: string;
  draftReply: string;
  rule: string;
}

export const BASE_PROMPT = [
  "You build full stack web apps from a plain-language request.",
  "Use TypeScript, React and Tailwind CSS on the front end and SQL for data.",
  "Run the app and read the errors before you say a change is done.",
];

export const TICKETS: TicketDef[] = [
  {
    id: "T-1041",
    subject: "A client can see everyone's bookings",
    customer: "Dana, salon owner",
    app: "salon-booker",
    kind: "Data leak",
    message:
      "One of my clients just sent me a screenshot. Her My bookings page lists other people's appointments, with their names. Please help today.",
    trace: [
      { who: "builder", text: "Add a My bookings page so each client can see their upcoming appointments." },
      { who: "agent", text: "I will add a query for upcoming bookings and a page that lists them." },
      { who: "tool", text: "write_file queries/my-bookings.sql" },
      { who: "tool", text: "run_app: 200 OK, 3 rows rendered" },
      { who: "agent", text: "Done. The page shows upcoming appointments." },
    ],
    file: "queries/my-bookings.sql",
    broken: "SELECT client, service, starts_at\nFROM bookings\nORDER BY starts_at;",
    suggestedFix:
      "SELECT client, service, starts_at\nFROM bookings\nWHERE client_id = :user_id\nORDER BY starts_at;",
    rootCause:
      "The query never filters by the signed-in user. The agent tested with one account and saw rows, so it called the page done.",
    draftReply:
      "Hi Dana, you were right. The My bookings query did not filter by the signed-in client. It does now, and I checked it as two different clients. Please publish the latest version, and tell me if anyone still sees a name that is not theirs.",
    rule: "Every query that reads user data filters on the signed-in user. Test it as two different users before saying it is done.",
  },
  {
    id: "T-1042",
    subject: "Revenue on my dashboard is too high",
    customer: "Marco, freelance designer",
    app: "invoice-pilot",
    kind: "Wrong numbers",
    message:
      "The dashboard says I billed far more than I did. It was fine until I asked for a paid column next to the billed total.",
    trace: [
      { who: "builder", text: "Show how much of each client's billing has been paid." },
      { who: "agent", text: "I will join payments onto invoices and sum both." },
      { who: "tool", text: "write_file queries/revenue-by-client.sql" },
      { who: "tool", text: "run_app: 200 OK, 2 rows rendered" },
      { who: "agent", text: "Done. The dashboard now shows billed and paid." },
    ],
    file: "queries/revenue-by-client.sql",
    broken:
      "SELECT i.client, SUM(i.amount) AS billed, SUM(p.amount) AS paid\nFROM invoices i\nLEFT JOIN payments p ON p.invoice_id = i.id\nGROUP BY i.client\nORDER BY i.client;",
    suggestedFix:
      "SELECT i.client, SUM(i.amount) AS billed, SUM(COALESCE(p.total, 0)) AS paid\nFROM invoices i\nLEFT JOIN (\n  SELECT invoice_id, SUM(amount) AS total FROM payments GROUP BY invoice_id\n) p ON p.invoice_id = i.id\nGROUP BY i.client\nORDER BY i.client;",
    rootCause:
      "An invoice with two payments appears twice after the join, so its amount is added twice. Payments must be totalled per invoice first.",
    draftReply:
      "Hi Marco, your invoices are fine. The dashboard counted an invoice once per payment, so part-paid work was added twice. Payments are now totalled per invoice first. Publish the latest version and the billed column will match your invoices.",
    rule: "Before joining a one-to-many table into a total, aggregate the many side first. Check totals against a row with two children.",
  },
  {
    id: "T-1043",
    subject: "Task list is blank after a rename",
    customer: "Priya, event planner",
    app: "run-sheet",
    kind: "Broken build",
    message:
      "I asked for done to become a status with todo, doing and done. Now the open tasks page is just empty. My event is Saturday.",
    trace: [
      { who: "builder", text: "Replace the done checkbox with a status: todo, doing, done." },
      { who: "tool", text: "migrate: ALTER TABLE tasks ADD status; DROP COLUMN done" },
      { who: "tool", text: "edit_file components/StatusPicker.tsx" },
      { who: "agent", text: "Done. Tasks now have a status." },
    ],
    file: "queries/open-tasks.sql",
    broken: "SELECT title, due\nFROM tasks\nWHERE done = 0\nORDER BY due;",
    suggestedFix: "SELECT title, status, due\nFROM tasks\nWHERE status <> 'done'\nORDER BY due;",
    rootCause:
      "The migration dropped the done column but this query still reads it. The page swallowed the error and showed an empty list.",
    draftReply:
      "Hi Priya, none of your tasks are lost. The list was still asking for the old done field. It now reads status and shows everything that is not done. Publish the latest version and your Saturday list will be back.",
    rule: "After a schema change, search every query for the old column names and run each one before saying the change is done.",
  },
  {
    id: "T-1044",
    subject: "Status colours disappear when published",
    customer: "Theo, market organiser",
    app: "stall-fees",
    kind: "Styling",
    message:
      "Paid, pending and overdue all look the same grey on the published site. I need to spot overdue stalls at a glance.",
    trace: [
      { who: "builder", text: "Colour the fee status: paid green, pending amber, overdue red." },
      { who: "agent", text: "I will build the Tailwind class from the status colour." },
      { who: "tool", text: "write_file components/status-classes.ts" },
      { who: "agent", text: "Done. Each status has its colour." },
    ],
    file: "components/status-classes.ts",
    broken:
      'const COLOUR = { paid: "green", pending: "amber", overdue: "red" };\n\nexport const statusClasses = (s: keyof typeof COLOUR) =>\n  `bg-${COLOUR[s]}-100 text-${COLOUR[s]}-800`;',
    suggestedFix:
      'const CLASSES = {\n  paid: "bg-green-100 text-green-800",\n  pending: "bg-amber-100 text-amber-800",\n  overdue: "bg-red-100 text-red-800",\n};\n\nexport const statusClasses = (s: keyof typeof CLASSES) => CLASSES[s];',
    rootCause:
      "Tailwind only generates classes it can read as whole words in the source. Names assembled at run time are never generated.",
    draftReply:
      "Hi Theo, the colours were being asked for in a way the publish step cannot see. Each status now names its colour in full. Publish the latest version: paid is green, pending amber and overdue red.",
    rule: "Write Tailwind class names in full. Never build one from pieces of a string.",
  },
];
