import type { Metadata } from "next";
import { Resolver } from "@/components/Resolver";

export const metadata: Metadata = { title: "Transfer portal athlete resolver (synthetic demo)" };

export default function Page() {
  return <Resolver kind="sports" />;
}
