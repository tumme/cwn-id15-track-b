import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import bcrypt from "bcryptjs";
import { pool } from "./db";

const initialAccounts = [
  { username: "staff1", role: "submitter", unit: "U1" },
  { username: "staff2", role: "submitter", unit: "U2" },
  { username: "reviewer1", role: "reviewer", unit: null },
  { username: "admin1", role: "admin", unit: null },
] as const;

export async function migrateAndSeed(): Promise<void> {
  const schema = await readFile(resolve(process.cwd(), "db/schema.sql"), "utf8");
  await pool.query(schema);
  const passwordHash = await bcrypt.hash("Hw-test-pass", 10);
  for (const account of initialAccounts) {
    await pool.query(
      `INSERT INTO users (username, password_hash, role, unit) VALUES ($1, $2, $3, $4)
       ON CONFLICT (username) DO NOTHING`,
      [account.username, passwordHash, account.role, account.unit],
    );
  }
}
