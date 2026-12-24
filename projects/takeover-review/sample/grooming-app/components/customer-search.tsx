"use client";

import { useState } from "react";
import { supabase } from "@/lib/browser-client";
import type { Customer } from "@/lib/types";

export function CustomerSearch() {
  const [found, setFound] = useState<Customer[]>([]);

  async function search(q: string) {
    const { data } = await supabase.rpc("search_customers", { q });
    setFound(data ?? []);
  }

  return (
    <>
      <input placeholder="Search" onChange={(event) => search(event.target.value)} />
      {found.map((customer) => (
        <p key={customer.id}>{customer.full_name}</p>
      ))}
    </>
  );
}
