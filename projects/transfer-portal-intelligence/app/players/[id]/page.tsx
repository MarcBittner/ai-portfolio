import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { RealPlayer } from "@/components/player/Real";
import { SamplePlayer } from "@/components/player/Sample";
import { ctx, idFromSlug, isReal } from "@/lib/ui";

export const metadata: Metadata = { title: "Player" };
export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const id = idFromSlug((await params).id), c = await ctx();
  if (!/^((fb|mb):\d{1,12}|a\d{1,6})$/.test(id)) notFound();
  return isReal(id) ? <RealPlayer id={id} c={c} /> : <SamplePlayer id={id} c={c} />;
}
