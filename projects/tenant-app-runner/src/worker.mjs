const apps = new Map();

process.on("message", async ({ id, app, n }) => {
  try {
    if (!apps.has(app)) apps.set(app, (await import(`./apps/${app}.mjs`)).default);
    apps.get(app)({ n });
    process.send({ id, ok: true });
  } catch {
    process.send({ id, ok: false });
  }
});
process.on("disconnect", () => process.exit(0));
process.send({ ready: true });
