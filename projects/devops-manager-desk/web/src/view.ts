export function signed(percent: number): string {
  return percent > 0 ? `+${percent}%` : `${percent}%`;
}

export function firstName(people: { id: string; name: string }[], id: string | null): string {
  return people.find((p) => p.id === id)?.name.split(" ")[0] ?? "No owner";
}
