import alerts from "./sample/alerts.csv?raw";
import clients from "./sample/clients.csv?raw";
import roster from "./sample/roster.csv?raw";
import type { Texts } from "./parse.ts";

export const SAMPLE: Texts = { alerts, clients, roster };
/** The sample is read on the Monday after its log week, so the first week that can still be changed starts 7 days later. */
export const SAMPLE_WEEK = "2026-11-16";
