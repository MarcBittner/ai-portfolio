import type { Task } from "./types.js";

// All data is invented. The answers hold deliberate mistakes of the kind a reviewer has to catch.
export const TASKS: Task[] = [
  {
    id: "sales-sheet",
    title: "Regional sales summary",
    tool: "Excel / Google Sheets",
    request:
      "Build a sheet of Q1 and Q2 sales by region with a growth % column and a total row. Use formulas so it updates when the numbers change.",
    source: {
      headers: ["Region", "Q1 sales", "Q2 sales"],
      rows: [
        ["North", "120", "150"],
        ["South", "200", "180"],
        ["East", "90", "117"],
        ["West", "160", "200"],
      ],
    },
    requirements: {
      cells: { D2: 25, D3: -10, D4: 30, D5: 25, B6: 570, C6: 647, D6: 13.5 },
    },
    artifact: {
      kind: "spreadsheet",
      rows: [
        ["Region", "Q1", "Q2", "Growth %"],
        ["North", 120, 150, "=(C2-B2)/B2*100"],
        ["South", 200, 180, "=(C3-B3)/B3*100"],
        ["East", 90, 117, "=(C4-B4)/C4*100"],
        ["West", 160, 200, 25],
        ["Total", "=SUM(B2:B4)", "=SUM(C2:C5)", "=(C6-B6)/B6*100"],
      ],
    },
  },
  {
    id: "survey-memo",
    title: "Help desk survey memo",
    tool: "Word / Google Docs",
    request:
      "Write a memo of at most 90 words on the help desk survey for the operations lead. Include a Findings section and a Next steps section.",
    source: {
      headers: ["Measure", "Result"],
      rows: [
        ["Survey month", "May"],
        ["Staff who answered", "212"],
        ["Satisfied with response time", "64 percent"],
        ["Satisfied with first fix", "71 percent"],
        ["Top complaint", "Password resets take too long"],
      ],
    },
    requirements: { sections: ["Findings", "Next steps"], maxWords: 90 },
    artifact: {
      kind: "document",
      blocks: [
        {
          id: "paragraph 1",
          heading: "Summary",
          text: "In May the help desk asked staff how support is going. A total of 212 people answered, and the overall picture is very encouraging across the board, with many positive signals that the team should be proud of as it moves forward into the next period of work.",
        },
        {
          id: "paragraph 2",
          heading: "Findings",
          text: "Response time satisfied 84 percent of staff. First fix satisfied 71 percent. Some people mentioned that password resets take too long, although this is a minor concern that is unlikely to matter much to the wider organisation in practice. Overall the team is well placed to keep building on this strong momentum.",
        },
      ],
    },
  },
  {
    id: "pilot-deck",
    title: "Meeting-notes pilot deck",
    tool: "PowerPoint / Google Slides",
    request:
      "Make a 3 slide deck on the meeting-notes assistant pilot for leadership, at most 4 bullets a slide, ending with a Recommendation slide.",
    source: {
      headers: ["Measure", "Result"],
      rows: [
        ["Pilot length", "6 weeks"],
        ["Teams", "4"],
        ["Meetings summarised", "310"],
        ["Summaries needing correction", "18 percent"],
        ["Time saved per meeting", "12 minutes"],
      ],
    },
    requirements: { sections: ["Recommendation"], maxBullets: 4 },
    artifact: {
      kind: "slides",
      slides: [
        { id: "slide 1", title: "Pilot scope", bullets: ["6 weeks", "4 teams", "310 meetings summarised"] },
        {
          id: "slide 2",
          title: "Results",
          bullets: [
            "20 minutes saved per meeting",
            "18 percent of summaries needed correction",
            "Teams liked the action lists",
            "Summaries arrived quickly",
            "Adoption grew over time",
          ],
        },
        { id: "slide 3", title: "Recommendation", bullets: ["Extend to all teams", "No review step is needed"] },
      ],
    },
  },
];
