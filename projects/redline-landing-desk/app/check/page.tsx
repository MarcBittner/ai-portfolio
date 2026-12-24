import type { Metadata } from "next";
import { OwnContract } from "@/components/OwnContract";

export const metadata: Metadata = { title: "Check your own contract" };

export default function Page() {
  return <OwnContract />;
}
