import divisions from "../sample/divisions.csv?raw";
import sheet from "../sample/hr-sheet.csv?raw";
import ledger from "../sample/contractor-ledger.csv?raw";
import logins from "../sample/logins.csv?raw";
import payroll from "../sample/payroll.csv?raw";
import wednesday from "../sample/payroll-wednesday.csv?raw";
import type { Texts } from "./types";

export const SAMPLE: Texts = { sheet, payroll, ledger, logins, divisions };
export const WEDNESDAY = { payroll: wednesday, asOf: "2026-03-11" };
