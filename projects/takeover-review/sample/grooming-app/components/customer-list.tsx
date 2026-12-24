"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { supabase } from "@/lib/browser-client";
import type { Customer } from "@/lib/types";

export function CustomerList() {
  const [customers, setCustomers] = useState<Customer[]>([]);

  useEffect(() => {
    supabase
      .from("customers")
      .select("id, full_name, email, phone")
      .order("full_name")
      .then(({ data }) => setCustomers(data ?? []));
  }, []);

  return (
    <ul>
      {customers.map((customer) => (
        <li key={customer.id}>
          <Link href={`/customers/${customer.id}`}>{customer.full_name}</Link>
        </li>
      ))}
    </ul>
  );
}
