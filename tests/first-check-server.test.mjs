// Run with Node 24: node --test tests/first-check-server.test.mjs
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {DatabaseSync} from "node:sqlite";
import test from "node:test";
import {handle, progress} from "../playground/hosted/first-check.mjs";

const schema = readFileSync(new URL("../playground/hosted/schema.sql", import.meta.url), "utf8");
const origin = "https://spec-probe.example";
const url = origin + "/api/first-check";

// Adapt D1's prepared statements and atomic batches to an isolated SQLite DB.
// Queue concurrent requests at the batch boundary, as one database writer does.
function database(t) {
  const sql = new DatabaseSync(":memory:");
  t.after(() => sql.close());
  sql.exec(schema);
  return {
    sql,
    pending: () => sql.prepare("SELECT count(*) AS n FROM pending_checks").get().n,
    prepare(query) {
      const stmt = sql.prepare(query);
      const bind = (...args) => ({
        bind,
        first: async name => stmt.get(...args)[name],
        all: () => ({results: stmt.all(...args)})
      });
      return bind();
    },
    async batch(statements) {
      await Promise.resolve();
      sql.exec("BEGIN");
      try {
        const results = statements.map(statement => statement.all());
        sql.exec("COMMIT");
        return results;
      } catch (error) {
        sql.exec("ROLLBACK");
        throw error;
      }
    }
  };
}

function post(db, key, headers = {}, body) {
  return handle(new Request(url, {
    method: "POST", headers: {origin, "X-Spec-Probe": key, ...headers}, body
  }), db);
}

async function send(db, key) {
  const response = await post(db, key);
  assert.equal(response.status, 200);
  assert.equal(response.headers.has("Set-Cookie"), false);
  assert.match(response.headers.get("Cache-Control"), /no-store/);
  return response.json();
}

async function begin(db) {
  const {ticket} = await send(db, "begin");
  assert.equal(typeof ticket, "string");
  return ticket;
}

async function checkTotal(db, total) {
  const response = await handle(new Request(url), db);
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), {total, goal: 100});
}

test("reading the tally or progress page never writes, even with a pending confirmation", async t => {
  const db = database(t);
  await checkTotal(db, 0);
  const ticket = await begin(db);
  db.sql.exec("PRAGMA query_only = ON");
  const page = await progress(db);
  assert.equal(page.status, 200);
  const html = await page.text();
  assert.match(html, /<progress[^>]*value="0"/);
  assert.ok(!html.includes(ticket));
  assert.equal(db.pending(), 1);
  await checkTotal(db, 0);
  assert.equal(db.sql.prepare("SELECT count(*) AS n FROM first_checks").get().n, 0);
});

test("invalid origins, unexpected data and unsupported methods leave no records", async t => {
  const db = database(t);
  for (const headers of [{origin: "https://elsewhere.example"}, {origin: "null"},
                         {"Sec-Fetch-Site": "cross-site"}]) {
    assert.equal((await post(db, "begin", headers)).status, 403);
  }
  assert.equal((await handle(new Request(url, {method: "POST"}), db)).status, 403);
  assert.equal((await post(db, "begin", {}, "test input")).status, 400);
  assert.equal((await post(db, "")).status, 400);
  assert.equal((await handle(new Request(url + "?input=1"), db)).status, 400);
  assert.equal((await handle(new Request(url, {method: "DELETE"}), db)).status, 405);
  assert.equal(db.pending(), 0);
  await checkTotal(db, 0);
});

test("unknown or expired tickets never count and the next submission clears stale tickets", async t => {
  const db = database(t);
  const expired = await begin(db);
  db.sql.exec("UPDATE pending_checks SET expires=unixepoch()-1");
  assert.deepEqual(await send(db, expired), {counted:false, closed:false});
  assert.equal(db.pending(), 0);
  assert.equal((await send(db, crypto.randomUUID())).counted, false);
  await checkTotal(db, 0);
});

test("two deliveries of one ticket count once and leave only the aggregate", async t => {
  const db = database(t);
  const ticket = await begin(db);
  const replies = await Promise.all([send(db, ticket), send(db, ticket)]);
  assert.deepEqual(replies.map(r => r.counted).sort(), [false,true]);
  assert.deepEqual(await send(db, ticket), {counted:false, closed:false});
  assert.equal(db.pending(), 0);
  await checkTotal(db, 1);
  const row = db.sql.prepare("SELECT * FROM first_checks").get();
  assert.deepEqual({...row}, {id:1, total:1});
});

test("only one confirmation wins the last spot, then even outstanding tickets stop working", async t => {
  const db = database(t);
  db.sql.exec("INSERT INTO first_checks(id,total) VALUES(1,99)");
  const [a,b,c] = await Promise.all([begin(db), begin(db), begin(db)]);
  const replies = await Promise.all([send(db, a), send(db, b)]);
  assert.deepEqual(replies.map(r => r.counted).sort(), [false,true]);
  assert.ok(replies.every(r => r.closed));
  assert.equal(db.pending(), 0);
  assert.deepEqual(await send(db, c), {counted:false, closed:true});
  assert.deepEqual(await send(db, "begin"), {closed:true});
  assert.equal(db.pending(), 0);
  await checkTotal(db, 100);
  assert.match(await (await progress(db)).text(), /<progress[^>]*value="100"/);
});

test("a missing database reports unavailability instead of a fabricated count", async () => {
  assert.equal((await post(undefined, "begin")).status, 503);
  assert.equal((await handle(new Request(url), undefined)).status, 503);
  const page = await progress(undefined);
  assert.equal(page.status, 503);
  assert.doesNotMatch(await page.text(), /<progress/);
});

test("the host can attach an empty stream to a zero-byte POST", async t => {
  const db = database(t);
  const r = await handle(new Request(url, {
    method: "POST", headers: {
      origin: new URL(url).origin, "X-Spec-Probe": "begin", "Content-Length": "0"
    }, body: new ReadableStream({start(controller) {controller.close();}}), duplex: "half"
  }), db);
  assert.equal(r.status, 200);
  assert.ok((await r.json()).ticket);
  await checkTotal(db, 0);
});
