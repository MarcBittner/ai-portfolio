import { MongoClient } from "mongodb";

export interface Store {
  kind: "memory" | "mongodb";
  put(id: string, doc: object): Promise<void>;
  get<T>(id: string): Promise<T | null>;
  close(): Promise<void>;
}

export function memoryStore(limit = 200): Store {
  const map = new Map<string, string>();
  return {
    kind: "memory",
    async put(id, doc) {
      map.delete(id);
      map.set(id, JSON.stringify(doc));
      if (map.size > limit) map.delete(map.keys().next().value!);
    },
    async get<T>(id: string) {
      const v = map.get(id);
      return v ? (JSON.parse(v) as T) : null;
    },
    async close() {},
  };
}

export async function mongoStore(uri: string): Promise<Store> {
  const client = await new MongoClient(uri).connect();
  const sessions = client.db("negotiator").collection<{ _id: string; doc: object; at: Date }>("sessions");
  await sessions.createIndex({ at: 1 }, { expireAfterSeconds: 86_400 });
  return {
    kind: "mongodb",
    async put(id, doc) {
      await sessions.replaceOne({ _id: id }, { doc, at: new Date() }, { upsert: true });
    },
    async get<T>(id: string) {
      return ((await sessions.findOne({ _id: id }))?.doc as T) ?? null;
    },
    close: () => client.close(),
  };
}

export const openStore = (): Promise<Store> => (process.env.MONGODB_URI ? mongoStore(process.env.MONGODB_URI) : Promise.resolve(memoryStore()));
