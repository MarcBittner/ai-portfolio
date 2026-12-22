import type { Board } from "./domain.js";

// Every person, unit and figure here is invented.
export function seed(): Board {
  return {
    product: "Offline inspection record assistant (flight-line maintenance)",
    pointsPerWeek: 8,
    steps: [
      { id: "s1", name: "Pull the job card and tech order", minutesPerShift: 35 },
      { id: "s2", name: "Inspect the aircraft, take notes by hand", minutesPerShift: 90 },
      { id: "s3", name: "Retype findings into the records system", minutesPerShift: 75 },
      { id: "s4", name: "Supervisor review and sign-off", minutesPerShift: 25 },
      { id: "s5", name: "Turn over to the next shift", minutesPerShift: 20 },
    ],
    observations: [
      { id: "o1", stepId: "s3", speaker: "Crew chief, night shift", role: "end_user", text: "I write it on my glove, then type it again at the desk an hour later. That is where I lose things." },
      { id: "o2", stepId: "s2", speaker: "Maintenance technician", role: "end_user", text: "Hands are greasy and there is no signal out here. I need to talk to it, not tap through menus." },
      { id: "o3", stepId: "s1", speaker: "Maintenance technician", role: "end_user", text: "Finding the right page of the tech order takes me longer than the check itself." },
      { id: "o4", stepId: "s4", speaker: "Squadron maintenance officer", role: "mission_owner", text: "My readiness rate drops when write-ups sit unsigned overnight. I need the sortie schedule to hold." },
      { id: "o5", stepId: "s4", speaker: "Program office contracting lead", role: "buyer", text: "If this goes past the pilot we need a price per unit and it has to fit this fiscal year's funding line." },
      { id: "o6", stepId: "s2", speaker: "Authorizing official", role: "authorizing_official", text: "Before it touches our network I need the data flow, the boundary diagram and proof that nothing leaves the device." },
      { id: "o7", stepId: "s5", speaker: "Program office contracting lead", role: "buyer", text: "Leadership would love a dashboard with trend charts for the quarterly budget review." },
    ],
    items: [
      { id: "i1", title: "Speak a finding and get a structured write-up, offline", points: 13, stage: "build", observationIds: ["o1", "o2", "o4"], dependsOn: [], commitment: { label: "Field demo to the squadron", week: 3 }, evidence: { acceptance: "A spoken finding becomes a write-up with part, fault and action filled, with the radio off.", userTrial: "Two technicians used the prototype on the line and corrected the part names." } },
      { id: "i2", title: "Tech order page lookup by job card", points: 8, stage: "spec", observationIds: ["o3"], dependsOn: [], evidence: {} },
      { id: "i3", title: "Data flow and boundary package for authorization", points: 5, stage: "concept", observationIds: ["o6"], dependsOn: [], commitment: { label: "Submit authorization package", week: 4 }, evidence: {} },
      { id: "i4", title: "Sign-off queue for the supervisor", points: 5, stage: "concept", observationIds: ["o4"], dependsOn: ["i1"], evidence: {} },
      { id: "i5", title: "Sync queued write-ups to the records system", points: 8, stage: "concept", observationIds: ["o1"], dependsOn: ["i1", "i3"], evidence: {} },
      { id: "i6", title: "Trend dashboard for budget review", points: 8, stage: "concept", observationIds: ["o7"], dependsOn: [], evidence: {} },
    ],
  };
}
