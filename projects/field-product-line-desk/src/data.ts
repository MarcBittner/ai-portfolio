import type { Desk } from "./core.ts";

export const seed: Desk = {
  product: "Offline inspection-log assistant for a vehicle maintenance bay (all data is made up)",
  stage: "spec",
  capacity: 8,
  roles: [
    { id: "end_user", name: "End user", who: "Crew chief in the maintenance bay", decides: "Whether the screen fits the job as it is done" },
    { id: "mission_owner", name: "Mission owner", who: "Maintenance squadron commander", decides: "Which outcome matters first" },
    { id: "buyer", name: "Buyer", who: "Program office contracting lead", decides: "What is funded and by when" },
    { id: "authorizing_official", name: "Authorizing official", who: "Information system authorizing official", decides: "Whether it may run and connect (ATO, ATC)" },
  ],
  observations: [
    { id: "O1", visit: "Bay visit, day 1, 06:10", note: "Crew chief writes the fault on a glove with a marker because the tablet has no signal inside the hangar, then retypes it at the desk." },
    { id: "O2", visit: "Bay visit, day 1, 14:30", note: "Shift change: the open faults are read aloud from memory. Two were missed." },
    { id: "O3", visit: "Bay visit, day 2, 07:45", note: "Gloves stay on. Small buttons are ignored and voice notes are asked for." },
  ],
  items: [
    { id: "PL-1", title: "Capture a fault with no network, sync later", evidence: ["O1"], askedBy: "end_user", value: 8, points: 3, due: 1, deps: [] },
    { id: "PL-2", title: "Shift handover list of open faults", evidence: ["O2"], askedBy: "mission_owner", value: 8, points: 3, due: 2, deps: ["PL-1"] },
    { id: "PL-3", title: "Glove-sized voice note entry", evidence: ["O3"], askedBy: "end_user", value: 5, points: 5, deps: ["PL-1", "UP-1"] },
    { id: "PL-4", title: "Audit log and access roles for authorization package", evidence: [], askedBy: "authorizing_official", value: 6, points: 3, due: 2, deps: [] },
    { id: "PL-5", title: "Install kit and runbook for the next site", evidence: [], askedBy: "buyer", value: 5, points: 2, due: 3, deps: ["PL-4"] },
    { id: "PL-6", title: "Dashboard of fault trends for leadership", evidence: [], askedBy: "buyer", value: 3, points: 5, deps: ["PL-2"] },
    { id: "UP-1", title: "Upstream: on-device speech-to-text interface", evidence: ["O3"], askedBy: "end_user", value: 5, points: 3, deps: [], upstream: true },
  ],
  approvals: [],
  evalOffline: null,
  packaged: false,
};
