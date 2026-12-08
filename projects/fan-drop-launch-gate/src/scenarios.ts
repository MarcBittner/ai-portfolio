import { Policy } from "./rules";

export const MAIN: Policy = {
  drops: [{ ops: ["get", "list"], who: "anyone" }, { ops: ["create", "update", "delete"], who: "admin" }],
  fans: [
    { ops: ["get"], who: "owner" },
    { ops: ["get"], who: "signedIn", fields: ["displayName", "tier"] },
    { ops: ["create", "update"], who: "owner", fields: ["displayName", "city", "birthDate", "email"] },
  ],
  presaves: [
    { ops: ["get", "delete"], who: "owner" },
    { ops: ["list"], who: "owner" },
    { ops: ["create"], who: "owner", fields: ["fanId", "trackId", "createdAt", "email"] },
  ],
  orders: [
    { ops: ["get"], who: "owner" },
    { ops: ["get", "list", "create"], who: "admin" },
    { ops: ["list"], who: "owner" },
    { ops: ["create"], who: "owner" },
    { ops: ["update"], who: "admin", fields: ["status"] },
  ],
};

export interface RulesScenario { id: string; title: string; story: string; policy: Policy }

const clone = (p: Policy): Policy => JSON.parse(JSON.stringify(p)) as Policy;

function leaderboard(): Policy {
  const p = clone(MAIN);
  p.fans = [{ ops: ["get"], who: "signedIn" }, { ops: ["create", "update"], who: "owner" }];
  return p;
}
function presaveEndpoint(): Policy {
  const p = clone(MAIN);
  p.presaves = [{ ops: ["get", "delete"], who: "owner" }, { ops: ["create"], who: "anyone" }, { ops: ["list"], who: "signedIn" }];
  return p;
}
function orderDashboard(): Policy {
  const p = clone(MAIN);
  p.orders = [{ ops: ["get", "list", "create"], who: "signedIn" }, { ops: ["update"], who: "owner" }];
  p.drops = [{ ops: ["get", "list"], who: "anyone" }, { ops: ["create", "update", "delete"], who: "signedIn" }];
  return p;
}

export const RULES_SCENARIOS: RulesScenario[] = [
  { id: "leaderboard", title: "PR: fan leaderboard and profile editing", story: "Opens fan profiles to every signed-in fan so the leaderboard can show names, and lets owners edit any field of their profile.", policy: leaderboard() },
  { id: "presave-endpoint", title: "PR: pre-save from the drop page", story: "Lets the pre-save button write without a profile lookup and lists pre-saves for a live counter.", policy: presaveEndpoint() },
  { id: "order-dashboard", title: "PR: merch order dashboard", story: "Shows orders to any signed-in user for support staff and lets buyers update their own order.", policy: orderDashboard() },
  { id: "main", title: "Current main (reference)", story: "The rules on main: every test passes.", policy: MAIN },
];
