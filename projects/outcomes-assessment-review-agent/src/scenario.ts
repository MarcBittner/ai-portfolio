export const SCENARIO = {
  note: "Illustrative scenario with invented people and numbers. It shows how the work is scoped and judged, not a real customer.",
  conversation: [
    { who: "Assessment coordinator", said: "We collect hundreds of student artifacts every term. They sit in a folder, and a committee reads a sample of them once a year. By then the course has already run again." },
    { who: "Department chair", said: "I do not need a smarter grader. I need to know which outcomes are being met this term, and I need a person to have looked at anything doubtful." },
    { who: "Faculty reviewer", said: "If it gives me a score I cannot trace to a sentence, I will not use it." },
  ],
  problem: "The product stores assessment artifacts and rubrics but has no review workflow. Turning the store into a workflow means intake, a scored proposal with evidence, a faculty decision, and a term report.",
  scope: [
    { call: "IN", item: "Agent proposes a level per artifact, with a quote for every criterion it counts.", why: "Faculty can check the proposal in seconds, which is the adoption blocker above." },
    { call: "IN", item: "Anything the agent doubts goes to faculty, with the reason.", why: "The chair asked for a person on every doubtful case." },
    { call: "IN", item: "Term report of attainment per outcome and section.", why: "The report is the answer to the chair's question." },
    { call: "IN", item: "A measured ship rule per outcome, fixed before the run.", why: "Leadership decides on evidence, not on a demo." },
    { call: "OUT", item: "Open-ended essay grading with a model alone.", why: "No way to trace a score to a sentence; fails the reviewer's test." },
    { call: "OUT", item: "Grade write-back to the student information system.", why: "Belongs to Integrations; the slice below defines what it will need." },
    { call: "LATER", item: "Roster and section sync from the student information system.", why: "Seeded sections stand in for it here." },
  ],
  platform: [
    "Platform: an audit log of every tool call and every faculty decision, and a per-institution switch for the agent.",
    "Integrations: section and roster feed in; approved levels out, with the artifact id as the idempotency key.",
    "Security: artifact text is untrusted input and is never executed or obeyed.",
  ],
  measure: [
    "Ship rule, set before the run: auto-accept an outcome only if exact agreement with faculty on auto-accepted artifacts is at least 90% and within one level is at least 98%.",
    "Otherwise every artifact for that outcome goes to faculty, and the agent only prepares the evidence.",
    "After launch the same numbers are recomputed on faculty overrides each term; a drop below the rule turns auto-accept off.",
  ],
};
