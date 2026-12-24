module.exports = {
  testEnvironment: "node",
  transform: { "^.+\\.tsx?$": "<rootDir>/jest.transform.js" },
  testMatch: ["<rootDir>/tests/**/*.test.ts?(x)"],
};
