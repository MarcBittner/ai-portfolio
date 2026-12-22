import { digest, egressAllowed, Image, METADATA_ADDRESS, restoreFiles, takeSnapshot } from "./images";

export interface EvalResult {
  name: string;
  pass: boolean;
  detail: string;
}

export function runEvals(image: Image): EvalResult[] {
  const files = { ...image.files, "/workspace/model.sql": "select 1" };
  const restored = restoreFiles(takeSnapshot("eval", "eval", image, files));
  return [
    { name: "boot time under 2s", pass: image.bootMs < 2000, detail: `${image.bootMs} ms` },
    { name: "metadata address blocked", pass: !egressAllowed(image, METADATA_ADDRESS), detail: METADATA_ADDRESS },
    { name: "unknown host denied", pass: !egressAllowed(image, "exfil.example.com"), detail: `allowlist: ${image.egressAllow.join(", ")}` },
    { name: "warehouse reachable", pass: egressAllowed(image, "warehouse.internal"), detail: "warehouse.internal" },
    { name: "snapshot round trip", pass: digest(restored) === digest(files), detail: digest(restored) },
  ];
}
