import { makeServer } from "./server";

makeServer().listen(Number(process.env.PORT ?? 8080), "0.0.0.0");
