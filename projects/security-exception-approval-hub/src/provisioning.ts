export const LISTS = [
  {
    title: "Security Requests",
    itemLevel: "Requesters read their own items; Department Leads read their department",
    fields: [
      ["Title", "Text"],
      ["RequestType", "Choice"],
      ["System", "Text"],
      ["Sensitivity", "Choice"],
      ["Severity", "Choice"],
      ["DaysNeeded", "Number"],
      ["Justification", "Note, hidden from Department Leads"],
      ["Status", "Choice"],
      ["DueAt", "DateTime"],
      ["ExpiresAt", "DateTime"],
      ["TicketId", "Text"],
    ],
    groups: { Requesters: "Add, read own", "Cyber Analysts": "Contribute", CISO: "Contribute", "Department Leads": "Read department" },
  },
  {
    title: "Approval History",
    itemLevel: "Append only",
    fields: [["RequestId", "Lookup"], ["Who", "Person"], ["Decision", "Text"], ["At", "DateTime"]],
    groups: { Requesters: "Read own", "Cyber Analysts": "Read", CISO: "Read", "Department Leads": "Read department" },
  },
  {
    title: "Flow Run Log",
    itemLevel: "Security team only",
    fields: [["RunId", "Text"], ["RequestId", "Lookup"], ["Status", "Choice"], ["FailedStep", "Text"]],
    groups: { Requesters: "No access", "Cyber Analysts": "Read, resubmit", CISO: "Read, resubmit", "Department Leads": "No access" },
  },
];
