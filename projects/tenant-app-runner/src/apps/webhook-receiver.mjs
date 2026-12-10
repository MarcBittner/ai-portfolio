export default function handle({ n }) {
  let signature = n;
  for (let i = 0; i < 12_000_000; i++) {
    signature = (Math.imul(signature, 31) + i) | 0;
  }
  return { verified: true, signature };
}
