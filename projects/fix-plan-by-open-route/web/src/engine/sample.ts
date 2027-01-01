import balancers from "../sample/load-balancers.json?raw";
import credentials from "../sample/credential-report.csv?raw";
import data from "../sample/customer-data.csv?raw";
import databases from "../sample/databases.json?raw";
import groups from "../sample/security-groups.json?raw";
import iam from "../sample/iam.json?raw";
import instances from "../sample/instances.json?raw";
import scan from "../sample/scan.csv?raw";
import tickets from "../sample/tickets.csv?raw";
import type { Files } from "./parse";

export const SAMPLE: Files = {
  "instances.json": instances, "security-groups.json": groups, "load-balancers.json": balancers, "databases.json": databases,
  "iam.json": iam, "credential-report.csv": credentials, "scan.csv": scan, "customer-data.csv": data, "tickets.csv": tickets,
};
export const SAMPLE_MONDAY = "2027-01-11";
export const SAMPLE_HOURS: Record<string, number> = { Engineering: 14, SRE: 6, IT: 6 };
