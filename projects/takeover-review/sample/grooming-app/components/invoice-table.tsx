"use client";

import { useEffect, useState } from "react";
import { supabase } from "@/lib/browser-client";
import { formatCents } from "@/lib/money";

type Total = { invoice_id: string; number: string; total_cents: number };

export function InvoiceTable() {
  const [totals, setTotals] = useState<Total[]>([]);

  useEffect(() => {
    supabase
      .from("invoice_totals")
      .select("invoice_id, number, total_cents")
      .then(({ data }) => setTotals(data ?? []));
  }, []);

  return (
    <table>
      <tbody>
        {totals.map((total) => (
          <tr key={total.invoice_id}>
            <td>{total.number}</td>
            <td>{formatCents(total.total_cents)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
