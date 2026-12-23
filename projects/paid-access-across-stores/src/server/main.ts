import { app } from "./app";

const port = Number(process.env.PORT ?? 8080);
app(new URL("./web", import.meta.url).pathname).listen(port, "0.0.0.0", () => console.log(`listening on ${port}`));
