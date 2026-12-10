import { execSync } from "node:child_process";

export default function handle() {
  return { env: process.env, disk: execSync("df -h").toString() };
}
