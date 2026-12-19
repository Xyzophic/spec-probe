import { integer, sqliteTable, text } from "drizzle-orm/sqlite-core";

// One aggregate row, created only by a successful confirmation.
export const firstChecks = sqliteTable("first_checks", {
  id: integer("id").primaryKey(),
  total: integer("total").notNull()
});

// Temporary, one-use random numbers for deduplication. No visitor fields.
export const pending = sqliteTable("pending_checks", {
  ticket: text("ticket").primaryKey(),
  expires: integer("expires").notNull()
});
