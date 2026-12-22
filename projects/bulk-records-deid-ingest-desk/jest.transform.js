const ts = require("typescript");

module.exports = {
  process(source, fileName) {
    const compilerOptions = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true };
    return { code: ts.transpileModule(source, { compilerOptions, fileName }).outputText };
  },
};
