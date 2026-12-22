import { makeServer } from "./app.mjs";

const port = Number(process.env.PORT) || 8080;
makeServer().listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
