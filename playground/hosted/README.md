# Voluntary first checks

The [progress page](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/progress) shows how many first checks visitors have chosen to report. The goal is 100. Anyone can inspect the [read-only total](https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/api/first-check). An empty tally is zero. A database failure returns HTTP 503 instead of a false zero.

## What triggers a report

1. A visitor runs a comparison and sees its result. The playground offers **Count my first check** or **No thanks**. The sample tests, page loads, syntax errors, downloads, CLI calls and installations do not count. The prompt requires a supported browser with local storage and Web Locks. It is disabled for local files, other deployed origins and browsers advertising WebDriver on the public site.
2. Nothing is submitted unless the visitor opts in. Both choices leave the same local flag so a later visit or a different tab in that browser will skip the prompt. There is no identifier in that flag.
3. On opt-in, [the client](../first-check.js) requests a random, single-use ticket and redeems it. Both requests are same-origin POSTs with empty bodies. The requests omit credentials and send only the origin as referrer. The browser retains the ticket temporarily so a lost acknowledgement can be retried without counting twice.
4. [The handler](first-check.mjs) checks the ticket, increments a single aggregate and deletes the spent ticket in the same D1 transaction. Tickets expire after five minutes. Abandoned tickets are cleared at the next submission. The database allows at most 256 pending tickets. On reaching 100 the handler clears outstanding tickets and stops issuing new ones.

The app stores no IP addresses, names, email, user accounts, cookies, fingerprints, referral paths, rules, guesses or results in the counter. Hosting infrastructure still processes normal network requests. Expired retry state on a closed browser is cleared on the next visit.

These are voluntary reports. Some people will skip reporting or share a browser. Others may clear storage or switch devices. A deliberately scripted client can submit reports. This count cannot establish unique human identities or total usage.

## Reproduce the behavior

Static users can ignore this directory entirely. Open the parent directory's index.html directly for a standalone checker. To run the optional reporting service with a Cloudflare D1 binding named DB, serve the playground files at the site root, excluding this directory and the Markdown guides. Mount the handler under /api/first-check and the progress page under /progress. For a Vinext app, copy these files into the indicated project paths.

| File | Destination |
| --- | --- |
| first-check.mjs | lib/first-check.mjs |
| confirmation-route.ts | app/api/first-check/route.ts |
| progress-route.ts | app/progress/route.ts |
| schema.ts | db/schema.ts |

Use your normal migration tooling to install the schema once. The exact [SQL](schema.sql) used by the hosted version is included for portability and isolated tests. Keep the client origin allowlist limited to deployments you operate. Loopback development uses a separate local database.

From the repository root, Node.js 24 can run the tests in memory. These make no live requests and never increase the published count.

```sh
node --test tests/first-check*.mjs
```
