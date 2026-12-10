const catalog = Array.from({ length: 200 }, (_, i) => ({ id: i, price: 100 + ((i * 37) % 900) }));

export default function handle({ n }) {
  const start = (n % 10) * 20;
  const page = catalog.slice(start, start + 20);
  return { items: page.length, total: page.reduce((sum, p) => sum + p.price, 0) };
}
