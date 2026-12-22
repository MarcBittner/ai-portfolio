import { fileURLToPath } from "node:url";
import { createApp } from "./app.js";
import { gatewayModel, type Model } from "./triage.js";

const base = process.env.LLM_GATEWAY_URL;
const model: Model = base ? gatewayModel(base) : async () => Promise.reject(new Error("no model configured"));
const port = Number(process.env.PORT ?? 8080);
createApp(model, fileURLToPath(new URL("./web", import.meta.url))).listen(port, () => console.log(`listening on ${port}`));
