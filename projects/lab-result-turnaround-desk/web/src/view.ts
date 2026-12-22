export function waited(hours: number): string {
  if (hours < 1) return "under 1 h";
  return hours < 48 ? `${Math.round(hours)} h` : `${(hours / 24).toFixed(1)} days`;
}

export function bottleneck(toSignOff: number, toTell: number): string {
  return toTell >= toSignOff ? "between sign-off and telling the patient" : "waiting for a clinician to sign off";
}
