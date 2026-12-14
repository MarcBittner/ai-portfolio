import { useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { create } from "zustand";

export interface Product {
  sku: string;
  name: string;
  price: number;
  stock: number;
}

export const useNet = create<{ fetches: number; cacheHits: number; ms: number }>(() => ({ fetches: 0, cacheHits: 0, ms: 0 }));

export async function fetchProducts(): Promise<Product[]> {
  const t = performance.now();
  const res = await fetch("/api/products");
  if (!res.ok) throw new Error(`products ${res.status}`);
  const body = (await res.json()) as { rows: Product[] };
  useNet.setState((s) => ({ fetches: s.fetches + 1, ms: Math.round(performance.now() - t) }));
  return body.rows;
}

export function useProducts() {
  const qc = useQueryClient();
  const warm = useRef(qc.getQueryData(["products"]) !== undefined);
  useEffect(() => {
    if (warm.current) useNet.setState((s) => ({ cacheHits: s.cacheHits + 1 }));
  }, []);
  return useQuery({ queryKey: ["products"], queryFn: fetchProducts, staleTime: 60_000 });
}
