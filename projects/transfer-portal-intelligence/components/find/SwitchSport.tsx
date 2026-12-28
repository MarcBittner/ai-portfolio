"use client";
import { useRouter } from "next/navigation";
import { setUi } from "@/components/Shell";

export function SwitchSport({ to, text }: { to: "football" | "basketball"; text: string }) {
  const router = useRouter();
  return <p className="muted flex flex-wrap items-center gap-x-3 gap-y-2">{text} <button type="button" className="btn2 btn-sm" onClick={() => { setUi({ sport: to }); router.refresh(); }}>Switch to {to}</button></p>;
}
