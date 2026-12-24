import tseslint from "typescript-eslint";

const closed = (group, message) => ({ "no-restricted-imports": ["error", { patterns: [{ group, message }] }] });

export default tseslint.config(
  { ignores: ["web/dist"] },
  ...tseslint.configs.recommended,
  {
    files: ["src/core/**/*.ts"],
    rules: closed(
      ["../adapters/*", "../app/*", "../http.ts", "../main.ts", "pg", "fastify", "libpg-query", "pgsql-deparser", "node:fs*", "node:net", "node:http*", "node:child_process"],
      "core holds the rules and imports no driver, parser, server or adapter",
    ),
  },
  {
    files: ["src/app/**/*.ts"],
    rules: closed(["../adapters/*", "../http.ts", "../main.ts", "pg", "fastify", "libpg-query", "pgsql-deparser"], "app talks to the outside through src/core/ports.ts"),
  },
);
