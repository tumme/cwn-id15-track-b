import { Pool, type PoolClient, type QueryResult, type QueryResultRow } from "pg";

const globalPool = globalThis as typeof globalThis & { vocPool?: Pool };
export const pool = globalPool.vocPool ?? new Pool({
  connectionString: process.env.DATABASE_URL ?? "postgres://voc:voc@localhost:5432/voc",
  max: 20,
  idleTimeoutMillis: 30_000,
});
if (process.env.NODE_ENV !== "production") globalPool.vocPool = pool;

export function query<T extends QueryResultRow = QueryResultRow>(sql: string, values: unknown[] = []): Promise<QueryResult<T>> {
  return pool.query<T>(sql, values);
}

export async function inTransaction<T>(fn: (client: PoolClient) => Promise<T>): Promise<T> {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    const value = await fn(client);
    await client.query("COMMIT");
    return value;
  } catch (error) {
    await client.query("ROLLBACK").catch(() => undefined);
    throw error;
  } finally {
    client.release();
  }
}
