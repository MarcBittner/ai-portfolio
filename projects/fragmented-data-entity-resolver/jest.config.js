module.exports = {
  testEnvironment: "node",
  testTimeout: 60000,
  moduleNameMapper: { "^@/(.*)$": "<rootDir>/$1" },
  testPathIgnorePatterns: ["/node_modules/", "/.next/"],
  modulePathIgnorePatterns: ["<rootDir>/.next/"],
  transform: {
    "^.+\\.ts$": ["ts-jest", { isolatedModules: true, diagnostics: false, tsconfig: { module: "commonjs", moduleResolution: "node", target: "es2022", esModuleInterop: true, resolveJsonModule: true } }],
  },
};
