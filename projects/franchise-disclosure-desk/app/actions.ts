"use server";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { reset } from "@/lib/db";
import * as desk from "@/lib/desk";

const text = (f: FormData, k: string) => String(f.get(k) ?? "");

async function me() {
  return (await cookies()).get("seat")?.value ?? desk.COUNSEL;
}

async function sit(userId: string) {
  (await cookies()).set("seat", userId, { httpOnly: true, sameSite: "lax", path: "/" });
}

async function run(form: FormData, work: (user: string) => Promise<string>) {
  const doc = text(form, "doc");
  let message: string;
  let kind = "said";
  try {
    message = await work(await me());
  } catch (error) {
    message = (error as Error).message;
    kind = "refused";
  }
  redirect(`/?${new URLSearchParams({ ...(doc ? { doc } : {}), [kind]: message })}`);
}

export async function switchSeat(form: FormData) {
  await sit(text(form, "seat"));
  const doc = text(form, "doc");
  redirect(doc ? `/?doc=${encodeURIComponent(doc)}` : "/");
}

export async function sendItem(form: FormData) {
  await run(form, async (u) => (await desk.sendToCounsel(u, text(form, "item")), "Sent to counsel."));
}

export async function saveItem(form: FormData) {
  await run(form, async (u) => (await desk.saveText(u, text(form, "item"), text(form, "body")), "Saved. The item is a draft again and needs counsel approval."));
}

export async function decideItem(form: FormData) {
  await run(form, async (u) => {
    const approve = text(form, "verdict") === "approve";
    await desk.decide(u, text(form, "item"), approve, text(form, "note"));
    return approve ? "Item approved." : "Returned to the brand with your note.";
  });
}

export async function publishDoc(form: FormData) {
  await run(form, async (u) => (await desk.publish(u, text(form, "doc")), "Published. The text is now locked."));
}

export async function deliverDoc(form: FormData) {
  await run(form, async (u) => (await desk.deliver(u, text(form, "doc"), text(form, "candidate")), "Sent to the candidate."));
}

export async function acknowledgeReceipt(form: FormData) {
  await run(form, async (u) => (await desk.acknowledge(u, text(form, "delivery")), "Receipt recorded."));
}

export async function tryToBreak(form: FormData) {
  await run(form, async (u) => (await desk.probe(u)).join(" "));
}

export async function resetData() {
  await reset();
  await sit(desk.COUNSEL);
  redirect("/?said=Sample+data+reset.");
}

export async function signUpBrand(form: FormData) {
  let owner: string;
  try {
    const n = (k: string) => {
      const v = Number(text(form, k));
      if (!text(form, k).trim() || !Number.isFinite(v) || v > 1e9) throw new Error("Fill in every figure with a number.");
      return v;
    };
    owner = await desk.signUp(text(form, "brand"), text(form, "owner"), Math.round(n("fee")), n("royalty"), Math.round(n("low")), Math.round(n("high")));
  } catch (error) {
    redirect(`/onboarding?${new URLSearchParams({ refused: (error as Error).message })}`);
  }
  await sit(owner);
  redirect(`/?said=${encodeURIComponent("Brand created. Four items are drafted from your answers. Send each one to counsel.")}`);
}
