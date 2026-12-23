import { init } from "./db.ts";
import { server } from "./http.ts";

await init();
const port = Number(process.env.PORT ?? 8080);
server.listen(port, () => console.log(`listening on ${port}`));
