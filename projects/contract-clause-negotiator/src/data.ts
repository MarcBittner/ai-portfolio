import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import type { Row } from "./ml.ts";

const root = process.env.APP_ROOT ?? process.cwd();
const gz = (name: string) => JSON.parse(gunzipSync(readFileSync(`${root}/data/${name}`)).toString("utf8"));

export const trainRows = (): Row[] => gz("train.json.gz");
export const testDocs = (): Row[][] => gz("test.json.gz");
export const artifact = (name: string) => `${root}/data/${name}`;
