const { GOLDENS, play } = require("../dist/src/evals/golden");

module.exports = class {
  id() { return "collections-agent"; }
  async callApi(id) {
    const g = GOLDENS.find((x) => x.id === id);
    const { state, failures } = await play(g, process.env.AGENT_CHANGE || "none");
    return { output: { failures, outcome: state.outcome, transcript: state.transcript.map((t) => `${t.who}: ${t.text}`) } };
  }
};
