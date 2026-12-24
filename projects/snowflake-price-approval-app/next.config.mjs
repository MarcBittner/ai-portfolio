export default {
  serverExternalPackages: ["@duckdb/node-api", "@duckdb/node-bindings", "snowflake-sdk"],
  // The pages read these files at run time.
  outputFileTracingIncludes: { "/**": ["./sql/**", "./spcs/**"] },
};
