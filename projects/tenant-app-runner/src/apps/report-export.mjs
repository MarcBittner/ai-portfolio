const recentExports = [];

export default function handle({ n }) {
  const rows = [];
  for (let i = 0; i < 40000; i++) {
    rows.push({ order: `${n}-${i}`, total: i * 1.07, status: "paid" });
  }
  recentExports.push(rows);
  return { rows: rows.length };
}
