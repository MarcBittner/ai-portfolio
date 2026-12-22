import { readFileSync } from 'node:fs';
import pg from 'pg';

const schema = readFileSync(new URL('./schema.sql', import.meta.url), 'utf8');

export async function openDb(url = process.env.DATABASE_URL) {
  if (!url) throw new Error('DATABASE_URL is not set');
  const pool = new pg.Pool({ connectionString: url, max: 5 });
  await pool.query(schema);
  return {
    query: (text, params) => pool.query(text, params),
    async tx(work) {
      const client = await pool.connect();
      try {
        await client.query('BEGIN');
        const result = await work((text, params) => client.query(text, params));
        await client.query('COMMIT');
        return result;
      } catch (error) {
        await client.query('ROLLBACK');
        throw error;
      } finally {
        client.release();
      }
    },
    close: () => pool.end(),
  };
}
