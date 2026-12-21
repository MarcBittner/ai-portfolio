import type { Metadata } from "next";
import { Resolver } from "@/components/Resolver";

export const metadata: Metadata = { title: "Fragmented-data entity resolver (synthetic demo)" };

export default function Page() {
  return <Resolver kind="customer" />;
}
