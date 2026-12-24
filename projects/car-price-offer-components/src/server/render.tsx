import { ApolloClient, ApolloProvider, InMemoryCache } from "@apollo/client";
import { SchemaLink } from "@apollo/client/link/schema";
import { renderToStringWithData } from "@apollo/client/react/ssr";
import { Provider } from "react-redux";
import { StaticRouter } from "react-router-dom/server";
import { App } from "../client/App";
import { initialSelection, makeStore, type Selection } from "../client/store";
import { areas, programs, vehicles } from "./data";
import { schema } from "./schema";

export function selectionFrom(query: Record<string, unknown>): Selection {
  const pick = (list: { id: string }[], value: unknown, fallback: string) => list.find((x) => x.id === value)?.id ?? fallback;
  return {
    vehicleId: pick(vehicles, query.vehicle, initialSelection.vehicleId),
    areaId: pick(areas, query.area, initialSelection.areaId),
    programId: pick(programs, query.program, initialSelection.programId),
    saved: [],
  };
}

export async function renderPage(url: string, visitor: string, selection: Selection): Promise<string> {
  const client = new ApolloClient({ ssrMode: true, link: new SchemaLink({ schema, context: { visitor } }), cache: new InMemoryCache() });
  const store = makeStore({ selection });
  const html = await renderToStringWithData(
    <ApolloProvider client={client}><Provider store={store}><StaticRouter location={url}><App /></StaticRouter></Provider></ApolloProvider>,
  );
  const boot = JSON.stringify({ apollo: client.extract(), selection }).replace(/</g, "\\u003c");
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Car Price Check: dealer offers against local prices</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="/styles.css">
</head>
<body>
<div id="root">${html}</div>
<script id="boot" type="application/json">${boot}</script>
<script type="module" src="/app.js"></script>
</body>
</html>`;
}
