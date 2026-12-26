import { readPlan } from "./csv";
import type { Plan } from "./model";

/** Everything here is invented: teams, seats, dates and amounts of work. */
export const SAMPLE_CSV = {
  teams: `team,upkeep
Edge devices,1
Data services,1
Operator apps,1
Shared platform,1.5`,
  people: `id,team,role,level,place,cleared,last_day
EDGE-M,Edge devices,manager,senior,Denver,yes,
EDGE-1,Edge devices,engineer,senior,Anchorage,yes,
EDGE-2,Edge devices,engineer,senior,Denver,yes,
EDGE-3,Edge devices,engineer,mid,New York,yes,
EDGE-4,Edge devices,engineer,mid,San Juan,yes,
EDGE-5,Edge devices,engineer,junior,Chicago,no,
DATA-M,Data services,manager,senior,New York,yes,
DATA-1,Data services,engineer,senior,New York,yes,
DATA-2,Data services,engineer,senior,San Juan,yes,
DATA-3,Data services,engineer,mid,Chicago,no,
DATA-4,Data services,engineer,mid,Los Angeles,yes,
DATA-5,Data services,engineer,mid,New York,yes,
APPS-M,Operator apps,manager,senior,Los Angeles,yes,
APPS-1,Operator apps,engineer,senior,Honolulu,yes,
APPS-2,Operator apps,engineer,senior,New York,yes,
APPS-3,Operator apps,engineer,mid,Los Angeles,no,
APPS-4,Operator apps,engineer,mid,Chicago,yes,
APPS-5,Operator apps,engineer,junior,San Juan,yes,
PLAT-M,Shared platform,manager,senior,Chicago,yes,
PLAT-1,Shared platform,engineer,senior,Chicago,yes,
PLAT-2,Shared platform,engineer,senior,Los Angeles,yes,
PLAT-3,Shared platform,engineer,senior,San Juan,yes,
PLAT-4,Shared platform,engineer,mid,Denver,yes,
PLAT-5,Shared platform,engineer,mid,New York,no,`,
  starts: `id,team,role,level,place,cleared,start,signed
R-101,Edge devices,engineer,mid,Denver,yes,2027-02-01,yes
R-102,Edge devices,engineer,junior,New York,no,2027-02-01,yes
R-103,Edge devices,engineer,senior,San Juan,yes,2027-04-05,no
R-104,Edge devices,engineer,mid,Chicago,yes,2027-04-05,no
R-105,Edge devices,engineer,mid,Anchorage,no,2027-04-05,no
R-106,Edge devices,engineer,mid,New York,no,2027-07-05,no
R-107,Edge devices,engineer,senior,Denver,yes,2027-07-05,no
R-108,Edge devices,engineer,junior,San Juan,no,2027-07-05,no
R-109,Edge devices,manager,senior,New York,yes,2027-10-04,no
R-110,Edge devices,engineer,mid,San Juan,yes,2027-10-04,no
R-111,Edge devices,engineer,mid,Chicago,no,2027-10-04,no
R-112,Edge devices,engineer,junior,Denver,no,2027-10-04,no
R-201,Data services,engineer,mid,New York,yes,2027-02-01,yes
R-202,Data services,engineer,mid,San Juan,yes,2027-03-01,yes
R-203,Data services,engineer,senior,Chicago,yes,2027-04-05,no
R-204,Data services,engineer,mid,New York,no,2027-04-05,no
R-205,Data services,engineer,junior,San Juan,no,2027-04-05,no
R-206,Data services,manager,senior,Chicago,yes,2027-07-05,no
R-207,Data services,engineer,mid,Los Angeles,yes,2027-07-05,no
R-208,Data services,engineer,mid,Denver,no,2027-07-05,no
R-209,Data services,engineer,senior,New York,yes,2027-07-05,no
R-210,Data services,engineer,mid,Chicago,no,2027-10-04,no
R-211,Data services,engineer,junior,New York,no,2027-10-04,no
R-212,Data services,engineer,mid,San Juan,no,2027-10-04,no
R-301,Operator apps,engineer,mid,Chicago,yes,2027-02-01,yes
R-302,Operator apps,engineer,mid,Guam,no,2027-04-05,no
R-303,Operator apps,engineer,senior,Los Angeles,yes,2027-04-05,no
R-304,Operator apps,engineer,mid,New York,no,2027-04-05,no
R-305,Operator apps,engineer,mid,Guam,yes,2027-07-05,no
R-306,Operator apps,engineer,junior,San Juan,no,2027-07-05,no
R-307,Operator apps,engineer,mid,Honolulu,no,2027-07-05,no
R-308,Operator apps,engineer,senior,Chicago,yes,2027-07-05,no
R-309,Operator apps,manager,senior,New York,yes,2027-10-04,no
R-310,Operator apps,engineer,mid,Guam,no,2027-10-04,no
R-311,Operator apps,engineer,mid,Los Angeles,no,2027-10-04,no
R-312,Operator apps,engineer,junior,New York,no,2027-10-04,no
R-401,Shared platform,engineer,senior,Denver,yes,2027-02-01,yes
R-402,Shared platform,engineer,mid,Chicago,yes,2027-04-05,no
R-403,Shared platform,engineer,mid,San Juan,no,2027-04-05,no
R-404,Shared platform,engineer,mid,Los Angeles,yes,2027-04-05,no
R-405,Shared platform,engineer,junior,New York,no,2027-07-05,no
R-406,Shared platform,engineer,senior,Chicago,yes,2027-07-05,no
R-407,Shared platform,manager,senior,Denver,yes,2027-07-05,no
R-408,Shared platform,engineer,mid,Anchorage,no,2027-07-05,no
R-409,Shared platform,engineer,mid,Denver,no,2027-10-04,no
R-410,Shared platform,engineer,mid,Los Angeles,yes,2027-10-04,no
R-411,Shared platform,engineer,junior,San Juan,no,2027-10-04,no
R-412,Shared platform,engineer,mid,Chicago,no,2027-10-04,no`,
  dates: `id,name,team,due,engineer_weeks,cleared,held
P-1,Field kit for offline sites,Edge devices,2027-06-25,80,yes,yes
P-2,Signed offline updates,Edge devices,2027-11-19,85,no,no
P-3,Partner data feeds,Data services,2027-07-30,130,no,yes
P-4,Operator map first release,Operator apps,2027-08-27,145,no,yes
P-5,One build pipeline for all teams,Shared platform,2027-08-13,118,no,yes
P-6,Second cloud region,Shared platform,2027-12-17,85,yes,no`,
};

export const SAMPLE_MONDAY = "2027-01-04";

export const samplePlan = (): Plan => {
  const read = readPlan(SAMPLE_CSV, SAMPLE_MONDAY, 52);
  if (!read.plan) throw new Error(read.errors.join("\n"));
  return read.plan;
};
