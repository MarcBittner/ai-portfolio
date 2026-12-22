import type { Role } from "./domain.js";

export const CASES: [string, Role][] = [
  ["I have to walk back to the hangar every time to check the page.", "end_user"],
  ["I lose ten minutes because the form logs me out and I redo it.", "end_user"],
  ["My hands are full; typing on that screen takes me forever.", "end_user"],
  ["I copy the serial numbers off the part onto my sleeve.", "end_user"],
  ["Mission capable rates are what I answer for, not the software.", "mission_owner"],
  ["We are deploying next month and my crews cannot carry a server.", "mission_owner"],
  ["If write-ups slip across shifts, the sortie count slips with them.", "mission_owner"],
  ["The commander sees readiness every morning.", "mission_owner"],
  ["The contract vehicle closes in September and funding is not certain.", "buyer"],
  ["Send me the licence terms and the cost for a second site.", "buyer"],
  ["Procurement needs a fixed price before the option year.", "buyer"],
  ["Is this funded next fiscal year or are we asking again?", "buyer"],
  ["I will not sign the ATO until the boundary is documented.", "authorizing_official"],
  ["Show me the data flow and which security control covers removable media.", "authorizing_official"],
  ["Who accepts the risk if the model output is wrong? I need that in the authorization.", "authorizing_official"],
  ["Approval to connect requires encryption at rest and an audit log.", "authorizing_official"],
];
