export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    const { getCtx } = await import("./lib/db");
    void getCtx();
  }
}
