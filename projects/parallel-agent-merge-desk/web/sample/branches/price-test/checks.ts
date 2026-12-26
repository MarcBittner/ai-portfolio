import { quote } from "./price";

check("Both prices are shown, each to about half of the visitors", () => {
  const seen = Array.from({ length: 1000 }, (_, i) => quote({ browserId: "b" + i }));
  same([...new Set(seen)].sort(), [14900, 17900], "prices shown");
  const low = seen.filter((c) => c === 14900).length;
  if (low < 450 || low > 550) fail(`${low} of 1000 visitors see the lower price.`);
});
