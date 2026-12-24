module.exports = {
  testEnvironment: "node",
  transform: { "\\.tsx?$": ["@swc/jest", { jsc: { parser: { syntax: "typescript" }, target: "es2022" } }] },
};
