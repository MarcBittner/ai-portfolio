const { transformSync } = require("esbuild");

module.exports = {
  process(source, filename) {
    const loader = filename.endsWith("x") ? "tsx" : "ts";
    return { code: transformSync(source, { loader, format: "cjs", jsx: "automatic", sourcemap: "inline", sourcefile: filename }).code };
  },
};
