import { readFileSync } from "node:fs";
import { createApp } from "./api.ts";
import { artifact, trainRows } from "./data.ts";
import { gatewayChat } from "./llm.ts";
import { openStore } from "./store.ts";

const json = (name: string) => JSON.parse(readFileSync(artifact(name), "utf8"));
const model = json("model.json");
Object.setPrototypeOf(model.vocab, null);

const port = Number(process.env.PORT ?? 8080);
const app = createApp({ model, bank: trainRows(), report: json("eval.json"), store: await openStore(), chat: gatewayChat }, "dist/public");
app.listen(port, () => console.log(`listening on ${port}`));
