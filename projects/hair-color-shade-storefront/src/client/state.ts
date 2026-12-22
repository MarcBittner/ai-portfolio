import { defineStore } from "pinia";
import { DEFAULT_PROFILE, type Profile } from "../shared/match";
import type { Session } from "../shared/store";

export type ServerView = Pick<Session, "bag" | "subscription" | "booking">;

export const useStore = defineStore("store", {
  state: () => ({
    bag: null as Session["bag"],
    subscription: null as Session["subscription"],
    booking: null as Session["booking"],
    profile: { ...DEFAULT_PROFILE } as Profile,
    searched: false,
    salonNote: "",
  }),
  actions: {
    apply(v: ServerView) {
      this.bag = v.bag;
      this.subscription = v.subscription;
      this.booking = v.booking;
    },
    async post<T extends ServerView = ServerView>(url: string, body: unknown): Promise<T> {
      const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }).catch(() => null);
      const data = r ? await r.json().catch(() => ({})) : {};
      if (!r?.ok) throw new Error(data.error ?? "We could not reach the store. Try again.");
      this.apply(data);
      return data as T;
    },
  },
});
