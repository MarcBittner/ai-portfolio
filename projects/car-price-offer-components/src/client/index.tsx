import { ApolloClient, ApolloProvider, HttpLink, InMemoryCache } from "@apollo/client";
import { hydrateRoot } from "react-dom/client";
import { Provider } from "react-redux";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import { makeStore } from "./store";

const boot = JSON.parse(document.getElementById("boot")!.textContent!);
const client = new ApolloClient({ link: new HttpLink({ uri: "/graphql" }), cache: new InMemoryCache().restore(boot.apollo) });
const store = makeStore({ selection: boot.selection });

hydrateRoot(
  document.getElementById("root")!,
  <ApolloProvider client={client}><Provider store={store}><BrowserRouter><App /></BrowserRouter></Provider></ApolloProvider>,
);
