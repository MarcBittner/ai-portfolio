import { execFileSync } from 'node:child_process';

/** Every run of the tests starts from the migrations, as a deployment does. */
export default function setup() {
  if (!process.env.DATABASE_URL) throw new Error('The tests need DATABASE_URL: a PostgreSQL database they may write to.');
  execFileSync('npm', ['run', 'migrate'], { stdio: 'pipe' });
}
