import crew from "./sample/crew.csv?raw";
import launches from "./sample/launches.csv?raw";
import parts from "./sample/parts.csv?raw";
import tests from "./sample/tests.csv?raw";
import type { Texts } from "./parse.ts";

export const SAMPLE: Texts = { launches, parts, tests, crew };
export const SAMPLE_MONDAY = "2027-01-11";
