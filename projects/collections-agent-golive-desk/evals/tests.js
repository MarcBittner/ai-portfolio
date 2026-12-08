const { GOLDENS } = require("../dist/src/evals/golden");

module.exports = GOLDENS.map((g) => ({
  description: `${g.category}: ${g.id}`,
  vars: { id: g.id },
  assert: [{ type: "javascript", value: "output.failures.length === 0" }],
}));
