import { createApp } from "./app.js";
import { gatewayModel } from "./model.js";

const model = gatewayModel(process.env.LLM_GATEWAY_URL || "https://llm-gateway.demo.tanglement.ai");
const port = Number(process.env.PORT || 8080);
createApp(model, new URL("../../public/", import.meta.url)).listen(port, () => console.log(`listening on ${port}`));
