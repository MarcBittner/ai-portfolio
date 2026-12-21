"use client";

import {
  ApolloClient,
  ApolloLink,
  ApolloProvider,
  HttpLink,
  InMemoryCache,
} from "@apollo/client";
import { useMemo, type ReactNode } from "react";

function makeClient(): ApolloClient<unknown> {
  const httpLink = new HttpLink({ uri: "/api/graphql" });
  const authLink = new ApolloLink((operation, forward) => {
    const token =
      typeof window !== "undefined" ? window.localStorage.getItem("cpc_token") : null;
    operation.setContext(
      ({ headers = {} }: { headers?: Record<string, string> }) => ({
        headers: {
          ...headers,
          ...(token ? { authorization: `Bearer ${token}` } : {}),
        },
      }),
    );
    return forward(operation);
  });
  return new ApolloClient({
    link: authLink.concat(httpLink),
    cache: new InMemoryCache(),
    defaultOptions: {
      watchQuery: { fetchPolicy: "network-only" },
      query: { fetchPolicy: "network-only" },
    },
  });
}

export function Providers({ children }: { children: ReactNode }) {
  const client = useMemo(() => makeClient(), []);
  return <ApolloProvider client={client}>{children}</ApolloProvider>;
}
