const validQuery = /^(\w+\s?)+$/;

export default function handle({ n }) {
  const query = n % 2 === 0 ? "waterproof hiking boots " : "aaaaaaaaaaaaaaaaaaaaaaaaaaa!";
  return { matched: validQuery.test(query) };
}
