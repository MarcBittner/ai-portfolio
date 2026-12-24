import mailboxes from "./sample/mailboxes.csv?raw";
import members from "./sample/members.csv?raw";
import permissions from "./sample/permissions.csv?raw";
import usage from "./sample/usage.csv?raw";
import type { Config } from "./core/rules";

export const SAMPLE = { mailboxes, permissions, members, usage };
export const SAMPLE_DOMAIN = "aerofab-us.example";
export const FIRST_FRIDAY = "2027-02-05";
export const SAMPLE_CONFIG: Config = {
  path: "separate", pilot: 20, later: 30, weekends: 5, blackouts: [{ department: "Finance", weekend: 4 }],
  together: [], done: {}, next: 1, notBefore: {},
};
