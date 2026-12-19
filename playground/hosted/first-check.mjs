// Optional first-use confirmations. The browser never sends a rule or result.
// D1 batch() executes all statements as a transaction, including the single-use
// ticket check and deletion. A retry can never spend the same ticket twice.
const headers = {
  "Cache-Control": "no-store, max-age=0",
  "Referrer-Policy": "no-referrer",
  "X-Content-Type-Options": "nosniff",
  "X-Robots-Tag": "noindex"
};
const json = (value, status=200) => Response.json(value, {status, headers});
const totalSQL = "SELECT COALESCE((SELECT total FROM first_checks WHERE id=1),0) AS total";
const ticketPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
export const goal = 100;

async function readTotal(db) {
  const total = await db.prepare(totalSQL).first("total");
  if (!Number.isInteger(total) || total < 0 || total > goal) throw Error("Invalid total");
  return total;
}

// Some fetch runtimes attach a zero-length stream to an empty POST.
// Inspect at most its first chunk. Never parse or store arbitrary input.
async function emptyBody(request) {
  if (Number(request.headers.get("content-length")) !== 0) return false;
  if (!request.body) return true;
  const reader = request.body.getReader();
  try {
    return (await reader.read()).done;
  } finally {
    reader.releaseLock();
  }
}

export async function handle(request, db) {
  try {
    const url = new URL(request.url);
    if (url.search) return json({error:"Unexpected parameters"},400);
    if (request.method === "GET") return json({total:await readTotal(db), goal});
    if (request.method !== "POST") return json({error:"Method not allowed"},405);
    const h = request.headers;
    if (!["http:", "https:"].includes(url.protocol) || h.get("origin") !== url.origin ||
        (h.has("sec-fetch-site") && h.get("sec-fetch-site") !== "same-origin")) {
      return json({error:"Same origin required"},403);
    }
    const key = h.get("x-spec-probe") || "";
    if (!(await emptyBody(request)) ||
        (key !== "begin" && !ticketPattern.test(key))) {
      return json({error:"Expected a confirmation without a body"},400);
    }
    const purge = db.prepare("DELETE FROM pending_checks WHERE expires <= unixepoch()");
    if (key === "begin") {
      const ticket = crypto.randomUUID();
      const [, inserted, state] = await db.batch([
        purge,
        db.prepare(`INSERT INTO pending_checks(ticket,expires)
          SELECT ?, unixepoch()+300 WHERE (${totalSQL}) < ?
          AND (SELECT COUNT(*) FROM pending_checks) < 256 RETURNING expires`).bind(ticket,goal),
        db.prepare(totalSQL)
      ]);
      if (state.results[0].total >= goal) return json({closed:true});
      if (!inserted.results.length) return json({error:"Busy"},429);
      return json({ticket});
    }
    const [changed,,state] = await db.batch([
      db.prepare(`INSERT INTO first_checks(id,total)
        SELECT 1, 1 FROM pending_checks WHERE ticket=? AND expires>unixepoch()
        ON CONFLICT(id) DO UPDATE SET total=total+1 WHERE total < ?
        RETURNING total`).bind(key,goal),
      db.prepare(`DELETE FROM pending_checks WHERE ticket=? OR expires<=unixepoch()
        OR (${totalSQL})>=?`).bind(key,goal),
      db.prepare(totalSQL)
    ]);
    return json({counted:changed.results.length === 1,closed:state.results[0].total >= goal});
  } catch {
    return json({error:"Counter unavailable"},503);
  }
}

export async function progress(db) {
  let total;
  try { total = await readTotal(db); } catch { total = null; }
  const title = total === goal ? "100 first checks confirmed" : "First checks";
  const readout = total === null ? "<p>The count is temporarily unavailable. Please try again later.</p>" :
    `<p class="quantity">${total}<span> / ${goal}</span></p>
    <progress max="${goal}" value="${total}" aria-label="Voluntary confirmations">${total} of ${goal}</progress>
    <p>${total === goal ? "We reached the goal. Counting has stopped." :
      "Voluntary confirmations from the browser playground."}</p>`;
  const page = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title} · Spec Probe</title><link rel="icon" href="/mark.svg"><link rel="stylesheet" href="/style.css">
<style>
main.wrap{max-width:680px;padding:clamp(2rem,6vh,5rem) 0}
h1{font-size:clamp(2rem,5vw,3.2rem);letter-spacing:-.05em}
.quantity{font:400 clamp(3rem,9vw,5rem)/1.15 var(--mono);color:var(--red);letter-spacing:-.07em;margin-top:1.5rem}
.quantity span{font-size:55%;color:var(--muted)}
progress{accent-color:var(--green);width:100%;height:1rem;margin:.8rem 0}
p{margin:.7rem 0 1.3rem;line-height:1.65}
h2{padding-top:1.7rem;margin-top:1.8rem;border-top:1px solid var(--metal);font-size:1.55rem}
main a{text-decoration:underline;text-underline-offset:4px}
</style></head>
<body><header><div class="bar wrap"><a class="brand" href="/"><img alt="" src="/mark.svg" width="34" height="34">Spec Probe</a>
<a href="/#retry">Playground</a></div><div class="scale wrap"></div></header>
<main class="wrap"><h1>${title}</h1>${readout}
<h2>What counts?</h2>
<p>After a comparison finishes, a visitor can choose “Count my first check”. Loading a page, passing sample tests or installing the CLI adds nothing. A browser that remembers the choice won’t ask again.</p>
<p>This measures reports, not verified identities. People can decline, share a browser, clear storage or use another device. Automated submissions are also possible.</p>
<h2>What leaves the device?</h2>
<p>The counter receives a confirmation using a single-use ticket. The app stores one total. It deletes spent tickets immediately. Unused tickets expire after five minutes and are cleared on the next submission.</p>
<p>Rules, guesses and answers stay in the browser. The counter stores no names, IP addresses, cookies or device identifiers. The host still handles normal web requests.</p>
<p><a href="/#retry">Try a challenge</a> · <a href="https://github.com/Xyzophic/spec-probe/tree/main/playground/hosted">Inspect the counter source</a></p>
</main></body></html>`;
  return new Response(page, {status:total === null ? 503 : 200,headers:{...headers,"Content-Type":"text/html; charset=utf-8"}});
}
