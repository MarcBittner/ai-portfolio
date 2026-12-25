import { connect } from "./store.js";
import { work } from "./upgrade.js";

const [space, version, die] = process.argv.slice(2);
const db = connect(2);
await work(db, space, Number(version), die === "die");
await db.end();
process.exit(0);
