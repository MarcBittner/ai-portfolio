import { createTRPCClient, httpBatchLink } from "@trpc/client";
import { create } from "zustand";
import type { AppRouter } from "../server/router.ts";
import type { Snapshot } from "../server/room.ts";
import type { Op } from "../shared/ops.ts";

const api = createTRPCClient<AppRouter>({ links: [httpBatchLink({ url: "/trpc" })] });

export const randomId = () => Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => (b % 36).toString(36)).join("");

const room = /^#[a-z0-9]{6,20}$/.test(location.hash) ? location.hash.slice(1) : randomId();
history.replaceState(null, "", `#${room}`);
export const me = `Guest ${10 + Math.floor(Math.random() * 90)}`;

type State = {
  snap: Snapshot | null;
  online: boolean;
  error: string;
  selected: string | null;
  select: (id: string | null) => void;
  send: (op: Op, who?: string) => Promise<boolean>;
  run: () => Promise<void>;
  reset: () => Promise<void>;
};

let socket: WebSocket;

export const useStore = create<State>((set, get) => ({
  snap: null,
  online: false,
  error: "",
  selected: null,
  select: (selected) => {
    if (selected === get().selected) return;
    set({ selected });
    if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ select: selected }));
  },
  send: async (op, who = me) => {
    try {
      await api.edit.mutate({ room, who, op });
      set({ error: "" });
      return true;
    } catch (e) {
      set({ error: (e as Error).message });
      return false;
    }
  },
  reset: async () => {
    try {
      set({ error: "" });
      await api.reset.mutate({ room, who: me });
    } catch (e) {
      set({ error: (e as Error).message });
    }
  },
  run: async () => {
    try {
      set({ error: "" });
      await api.run.mutate({ room, who: me });
    } catch (e) {
      set({ error: (e as Error).message });
    }
  },
}));

export function connect() {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  socket = new WebSocket(`${scheme}://${location.host}/room?room=${room}&who=${encodeURIComponent(me)}`);
  socket.onmessage = (e) => useStore.setState({ snap: JSON.parse(e.data), online: true });
  socket.onclose = () => {
    useStore.setState({ online: false });
    setTimeout(connect, 1500);
  };
}
