import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../playground/first-check.js", import.meta.url), "utf8");
const prod = "https://spec-probe.ofdlubgxtombtzzr.chatgpt.site";
const ticket = "12345678-1234-4234-8234-123456789abc";
const accepted = {counted: true, closed: false};

function browser() {
  const data = new Map(), calls = [], replies = [];
  let running = Promise.resolve();
  const locks = {
    request(name, fn) {
      const task = running.then(fn);
      running = task.catch(() => {});
      return task;
    }
  };
  const storage = {
    setItem: (key, value) => data.set(key, value),
    getItem: key => data.get(key) ?? null,
    removeItem: key => data.delete(key)
  };
  const clock = {now: 10000};
  function tab(origin = prod, overrides = {}) {
    const ui = {};
    for (const id of ["trial","trialNote","trialStatus","trialChoices","countTrial","skipTrial"])
      ui[id] = {hidden: id === "trial", textContent:""};
    const timers = new Map();
    const env = {
      document: {getElementById: id => ui[id]},
      location: {origin}, navigator: {locks}, localStorage: storage,
      Date: {now: () => clock.now}, AbortSignal,
      setTimeout(fn, delay) { timers.set(fn, clock.now + delay); return fn; },
      clearTimeout(fn) { timers.delete(fn); },
      async fetch(url, options) {
        calls.push([url,options]);
        const reply = replies.shift();
        if (reply instanceof Error) throw reply;
        return {ok:reply !== undefined, json:async () => reply};
      },
      ...overrides
    };
    vm.runInNewContext(source, env);
    return {
      ui,
      completed: env.SpecTrial.completed,
      click: (button = ui.countTrial, isTrusted = true) => button.onclick?.({isTrusted,currentTarget:button}),
      async tick(ms) {
        clock.now += ms;
        for (const [fn, time] of [...timers]) if (clock.now >= time) {
          timers.delete(fn);
          await fn();
        }
      }
    };
  }
  return {tab, calls, replies, data, clock, locks, storage,
    headers: () => calls.map(([,opts]) => opts.headers["X-Spec-Probe"])};
}

test("only a trusted opt-in after a comparison sends anything", async () => {
  const b = browser(), page = b.tab();
  assert.equal(page.ui.trial.hidden, true);
  await page.click();
  await page.completed();
  assert.equal(page.ui.trial.hidden, false);
  await page.click(page.ui.countTrial, false);
  assert.deepEqual(b.calls, []);
  assert.equal(b.data.size, 0);
  await page.click(page.ui.skipTrial);
  await page.completed();
  const reload = b.tab();
  await reload.completed();
  assert.equal(reload.ui.trial.hidden, true);
  assert.deepEqual(b.calls, []);
  assert.deepEqual([...b.data.values()], ["done"]);
});

test("concurrent tabs, double clicks, rerenders and reloads contribute at most once", async () => {
  const b = browser(), first = b.tab(), second = b.tab();
  b.replies.push({ticket}, accepted);
  await Promise.all([first.completed(), second.completed()]);
  await Promise.all([first.click(), first.click(), second.click()]);
  assert.match(first.ui.trialStatus.textContent, /was counted/);
  assert.equal(second.ui.trialChoices.hidden, true);
  await first.completed();
  await first.click();
  const reload = b.tab();
  await reload.completed();
  assert.equal(reload.ui.trial.hidden, true);
  assert.deepEqual(b.headers(), ["begin", ticket]);
  for (const [url,opts] of b.calls) {
    assert.equal(url, "/api/first-check");
    assert.deepEqual(Object.keys(opts.headers), ["X-Spec-Probe"]);
    assert.equal(opts.method, "POST");
    assert.equal(opts.credentials, "omit");
    assert.equal(opts.mode, "same-origin");
    assert.equal(opts.referrerPolicy, "origin");
    assert.equal(opts.redirect, "error");
    assert.equal(opts.body, undefined);
  }
  assert.deepEqual([...b.data.values()], ["done"]);
});

test("uncertain replies preserve only the same short-lived receipt across visits", async () => {
  const b = browser(), first = b.tab();
  b.replies.push({ticket}, Error("lost reply"), {counted:false, closed:false});
  await first.completed();
  await first.click();
  assert.match(first.ui.trialStatus.textContent, /can’t tell/);
  assert.match([...b.data.values()][0], /12345678/);
  const reload = b.tab();
  await reload.completed();
  assert.deepEqual(b.headers(), ["begin", ticket]);
  await reload.click();
  await reload.click();
  assert.deepEqual(b.headers(), ["begin", ticket, ticket]);
  assert.match(reload.ui.trialStatus.textContent, /may already/);
  assert.deepEqual([...b.data.values()], ["done"]);
});

test("five-minute window never extends on retry and expires even after closing the tab", async () => {
  for (const closed of [true,false]) {
    const b = browser(), page = b.tab();
    b.replies.push({ticket}, undefined, {counted:true}); // malformed second reply
    await page.completed();
    await page.click();
    await page.tick(299999);
    await page.click();
    if (closed) {
      b.clock.now++;
      await b.tab().completed();
    } else await page.tick(1);
    await page.click();
    assert.deepEqual([...b.data.values()], ["done"]);
    assert.deepEqual(b.headers(), ["begin", ticket, ticket]);
  }
});

test("a closed goal or invalid begin response never causes a redemption", async () => {
  const b = browser(), page = b.tab();
  b.replies.push({ticket:"broken"}, {closed:true});
  await page.completed();
  await page.click();
  assert.equal(page.ui.countTrial.disabled,false);
  assert.equal(b.data.size,0);
  await page.click();
  await page.click();
  assert.deepEqual(b.headers(), ["begin", "begin"]);
  assert.deepEqual([...b.data.values()], ["done"]);
  assert.match(page.ui.trialStatus.textContent,/already been reached/);
});

test("offline copies, other sites, automated production visits and failed storage stay silent", async () => {
  const b = browser();
  for (const page of [
    b.tab("null"), b.tab(prod+".example.org"), b.tab("http://localhost.example.org"),
    b.tab(prod,{navigator:{locks:b.locks,webdriver:true}}),
    b.tab(prod,{navigator:{}}), b.tab(prod,{localStorage:null}),
    b.tab(prod,{localStorage:{...b.storage,setItem(){throw Error("blocked");}}})
  ]) {
    await page.completed();
    await page.click();
  }
  assert.deepEqual(b.calls, []);
  for (const origin of ["http://127.0.0.1:4173","http://localhost:4000"]) {
    const local = b.tab(origin);
    await local.completed();
    assert.equal(local.ui.trial.hidden,false);
  }
});

test("the last accepted confirmation announces the milestone and stops", async () => {
  const b = browser(), page = b.tab();
  b.replies.push({ticket}, {counted:true, closed:true});
  await page.completed();
  await page.click();
  assert.match(page.ui.trialStatus.textContent, /reached 100/);
  await page.click();
  assert.deepEqual(b.headers(), ["begin", ticket]);
});

test("failure to persist the pending receipt prevents redemption", async () => {
  const b = browser();
  const page = b.tab(prod,{localStorage:{...b.storage, setItem(k,v){
    if (v !== "done") throw Error("full");
    b.storage.setItem(k,v);
  }}});
  b.replies.push({ticket}, accepted);
  await page.completed();
  await page.click();
  assert.deepEqual(b.headers(), ["begin"]);
  assert.match(page.ui.trialStatus.textContent,/unavailable/);
});
