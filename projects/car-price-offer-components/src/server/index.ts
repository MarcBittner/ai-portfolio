import { createApp } from "./app";

const port = Number(process.env.PORT ?? 8080);
void createApp().then((app) => app.listen(port, "0.0.0.0", () => console.log(`listening on ${port}`)));
