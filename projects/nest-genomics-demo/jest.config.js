module.exports = {
  roots: ["<rootDir>/test"],
  testRegex: ".*\\.spec\\.ts$",
  transform: { "^.+\\.ts$": ["ts-jest", { tsconfig: "tsconfig.json", diagnostics: true }] },
  testEnvironment: "node",
  testTimeout: 30000,
  maxWorkers: 1,
};
