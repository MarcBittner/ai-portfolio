import type { RuleId } from "./types";

export interface Planted { name: string; breaks: RuleId | null; code: string }

type Edit = [from: string, to: string];
const KEYSET = "' AND (o.placed_at < :at OR (o.placed_at = :at AND o.id < :id))'";

const VERSIONS: { name: string; breaks: RuleId | null; edits: Edit[] }[] = [
  { name: "Correct version", breaks: null, edits: [] },
  { name: "Correct version, written another way", breaks: null, edits: [[KEYSET, "' AND (o.placed_at, o.id) < (:at, :id)'"]] },
  { name: "Next page starts after the time only", breaks: "once", edits: [[KEYSET, "' AND o.placed_at < :at AND :id > 0'"]] },
  { name: "Brackets missing around OR", breaks: "own", edits: [[KEYSET, "' AND o.placed_at < :at OR o.placed_at = :at AND o.id < :id'"]] },
  {
    name: "Pages counted with OFFSET", breaks: "once",
    edits: [
      ["            [$placedAt, $id] = explode('|', base64_decode($after));\n", ""],
      [`            $where .= ${KEYSET};\n`, ""],
      ["            $params += ['at' => $placedAt, 'id' => (int) $id];\n", ""],
      ["$this->load($where, $params, $first + 1)", "$this->load($where, $params, ($first + 1) . ' OFFSET ' . (int) $after)"],
      ["base64_encode($last['placedAt'] . '|' . $last['id'])", "(string) ((int) $after + $first)"],
      ["array $params, int $limit", "array $params, int|string $limit"],
    ],
  },
  { name: "A full last page promises one more", breaks: "once", edits: [["$hasNextPage = count($rows) > $first;", "$hasNextPage = count($rows) >= $first;"]] },
  {
    name: "Order opened by number without the company", breaks: "own",
    edits: [
      ["'o.id = :id AND o.company_id = :company'", "'o.id = :id'"],
      ["['id' => $id, 'company' => $viewer->companyId]", "['id' => $id]"],
    ],
  },
  { name: "Orders joined only to existing invoices", breaks: "open", edits: [["LEFT JOIN invoices", "JOIN invoices"]] },
  {
    name: "Total rounded once, not by line", breaks: "money",
    edits: [
      ["            $net = $line['quantity']", "            $total += $line['quantity']"],
      ["            $total += intdiv($net + 5000, 10000);\n", ""],
      ["        return $total;", "        return intdiv($total + 5000, 10000);"],
    ],
  },
  {
    name: "Lines read order by order", breaks: "cost",
    edits: [
      ["        $lines = $this->linesOf(array_column($orders, 'id'));\n", ""],
      ["$lines[$o['id']] ?? []", "$this->linesOf([$o['id']])[$o['id']] ?? []"],
    ],
  },
];

/** Two right and eight wrong versions of the change, made from the correct file. */
export function plantedVersions(correct: string): Planted[] {
  return VERSIONS.map(({ name, breaks, edits }) => ({
    name, breaks,
    code: edits.reduce((code, [from, to]) => {
      if (code.split(from).length !== 2) throw new Error(`${name}: expected once: ${from}`);
      return code.replace(from, () => to);
    }, correct),
  }));
}
