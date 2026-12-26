import type { Settings } from "./types";

export const SETTINGS: Settings = { horizon: 4, weeksPerEngineer: 11, weekCost: 4200, stopCost: 2400, estimatePct: 50, logWeeks: 13, contract: 0 };

const teams = `team,engineers,keep_running_weeks
Platform,5,16
Applications,6,16
Payments,4,11
Data and AI,4,9
`;

const work = `work,sponsor,claimed_per_year,evidence,cash_once,cash_per_year,quarters,due_by_quarter,option_of,needs,fixes_cause,removes_percent,Platform,Applications,Payments,Data and AI
Instant offers for brokers,CEO,1800000,estimate,0,0,1,,,Core database fix,,,7,22,0,6
Daily payment file controls,Finance,0,finance,0,0,1,1,,,Payment file retries,70,9,0,12,0
Read copy for the core database,Platform lead,0,finance,0,60000,1,,Core database fix,,Core database locks,55,9,4,0,0
Split the core database by domain,Platform lead,0,finance,120000,90000,2,,Core database fix,,Core database locks,92,30,16,10,0
Automated releases with rollback,Applications lead,0,finance,15000,0,1,,,,Hand-run releases,75,10,5,0,0
Second bank data provider,Underwriting,0,finance,0,60000,1,,,,Bank data feed drops,80,2,0,10,0
Rewrite the underwriting screen,Underwriting,400000,estimate,0,0,2,,,,Underwriting screen code,80,4,38,0,0
Renewal offers in the customer portal,Sales,620000,finance,0,0,1,,,,,,2,26,3,4
AI bank statement reader,Underwriting,1100000,pilot,0,0,1,,,,,,2,8,0,14
AI call assistant for sales,Sales,750000,pilot,0,0,1,,,,,,1,6,0,9
AI coding assistant for all engineers,Technology,900000,pilot,0,0,1,,,,,,3,2,0,0
New data warehouse,Finance,500000,estimate,80000,110000,2,,,,,,10,0,2,26
`;

const pilots = `work,without_cases,without_minutes,without_sd,without_errors,with_cases,with_minutes,with_sd,with_errors,cases_per_year,dollars_per_hour,cost_per_error,tool_cost_per_case
AI bank statement reader,240,43,16,12,240,21,13,14,26000,58,140,0.6
AI call assistant for sales,60,18,11,4,60,15.5,12,5,48000,46,35,0.35
AI coding assistant for all engineers,180,410,220,11,180,340,210,20,3400,105,1900,4
`;

const incidents = `incident,date,showed_in,cause,team,engineer_hours,funding_stopped_hours
INC-201,2026-09-29,Underwriting screen,Core database locks,Platform,38,4
INC-201,2026-09-29,Underwriting screen,Core database locks,Applications,26,4
INC-202,2026-10-02,Broker portal,Hand-run releases,Applications,22,2
INC-202,2026-10-02,Broker portal,Hand-run releases,Platform,14,2
INC-203,2026-10-06,Underwriting screen,Core database locks,Platform,44,5
INC-203,2026-10-06,Underwriting screen,Core database locks,Applications,18,5
INC-204,2026-10-08,Bank data import,Bank data feed drops,Payments,30,3
INC-205,2026-10-13,Underwriting screen,Underwriting screen code,Applications,28,0
INC-206,2026-10-15,Daily payment file,Payment file retries,Payments,42,1
INC-207,2026-10-20,Funding queue,Core database locks,Platform,52,6
INC-207,2026-10-20,Funding queue,Core database locks,Payments,24,6
INC-207,2026-10-20,Funding queue,Core database locks,Data and AI,20,6
INC-208,2026-10-23,Underwriting screen,Hand-run releases,Applications,30,3
INC-208,2026-10-23,Underwriting screen,Hand-run releases,Platform,16,3
INC-209,2026-10-27,Underwriting screen,Core database locks,Platform,48,4
INC-209,2026-10-27,Underwriting screen,Core database locks,Applications,32,4
INC-210,2026-10-30,Bank data import,Bank data feed drops,Payments,36,4
INC-210,2026-10-30,Bank data import,Bank data feed drops,Applications,12,4
INC-211,2026-11-04,Reports,Core database locks,Data and AI,44,0
INC-211,2026-11-04,Reports,Core database locks,Platform,30,0
INC-212,2026-11-09,Underwriting screen,Underwriting screen code,Applications,24,1
INC-213,2026-11-12,Broker portal,Hand-run releases,Applications,26,2
INC-213,2026-11-12,Broker portal,Hand-run releases,Platform,20,2
INC-214,2026-11-17,Underwriting screen,Core database locks,Platform,56,5
INC-214,2026-11-17,Underwriting screen,Core database locks,Applications,34,5
INC-215,2026-11-20,Daily payment file,Payment file retries,Payments,46,1
INC-216,2026-11-24,Bank data import,Bank data feed drops,Payments,34,4
INC-217,2026-12-01,Funding queue,Core database locks,Platform,60,5
INC-217,2026-12-01,Funding queue,Core database locks,Applications,30,5
INC-218,2026-12-04,Underwriting screen,Bank data feed drops,Payments,28,3
INC-218,2026-12-04,Underwriting screen,Bank data feed drops,Applications,16,3
INC-219,2026-12-09,Broker portal,Hand-run releases,Applications,24,2
INC-219,2026-12-09,Broker portal,Hand-run releases,Platform,18,2
INC-220,2026-12-15,Underwriting screen,Core database locks,Platform,46,4
INC-220,2026-12-15,Underwriting screen,Core database locks,Applications,28,4
`;

export const SAMPLE = { teams, work, pilots, incidents };
