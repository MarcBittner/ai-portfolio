export const UNSAFE = `// New feature: let the phone line look up a client before a visit
const apiKey = "constructed-example-value";

app.route("GET", "/clients/:id", async (req) => {
  const client = tables.clients.find((c) => c.id === req.params.id);
  console.log("lookup", client.doorCode);
  return db.query("SELECT * FROM visits WHERE client = '" + req.params.id + "'");
});

export async function runModelStep(step) {
  return tools[step.name](step.args);
}
`;

export const FIXED = `// The same feature, written the safe way
const apiKey = process.env.VOICE_API_KEY;

app.route("GET", "/clients/:id", requires("client:care-note"), async (req, store) => {
  const note = store.careNote(req.client);
  console.log("lookup", req.params.id);
  return db.query("SELECT time FROM visits WHERE client = $1", [req.params.id]);
});

export async function runModelStep(step, store) {
  return runAllowed(store, step.name, step.args);
}
`;
