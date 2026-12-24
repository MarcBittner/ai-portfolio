export function StatTile({ label, value }: { label: string; value: number }) {
  return (
    <p>
      {label}: <strong>{value}</strong>
    </p>
  );
}
