// Reporting is optional. The checker can run without this file or the endpoint.
(() => {
  "use strict";
  globalThis.SpecTrial = { completed() {} };
  const production = location.origin === "https://spec-probe.ofdlubgxtombtzzr.chatgpt.site";
  const local = /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(location.origin);
  if ((!local && !production) || (production && navigator.webdriver) || !navigator.locks?.request) return;

  const key = "spec-probe.first-check";
  const ttl = 5 * 60 * 1000;
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
  const $ = id => document.getElementById(id);
  let busy = false, finished = false, timer;
  const expired = "The retry window has closed. We can’t tell whether your check was counted.";

  // Only the one-use receipt is temporary. After a decision, the same flag
  // prevents another prompt whether the visitor contributed or declined.
  function read() {
    const value = localStorage.getItem(key);
    if (value === null || value === "done") return value;
    const pending = JSON.parse(value);
    if (!valid(pending.ticket) || !Number.isSafeInteger(pending.until)) throw Error("Invalid receipt");
    return pending;
  }
  function valid(ticket) {
    return typeof ticket === "string" && uuid.test(ticket);
  }
  function store(value) {
    localStorage.setItem(key, value);
    if (localStorage.getItem(key) !== value) throw Error("Storage unavailable");
  }
  function close(message) {
    clearTimeout(timer);
    finished = true;
    $("trialChoices").hidden = $("trialNote").hidden = true;
    $("trialStatus").textContent = message;
  }
  function finish(message) {
    store("done");
    close(message);
  }
  function unavailable() {
    if (!$("trial").hidden) close("Reporting is unavailable. Your local checks still work.");
  }
  // Recheck under the same lock before expiring a receipt from another tab.
  function watch(pending) {
    clearTimeout(timer);
    const remaining = pending.until - Date.now();
    if (remaining <= 0 || remaining > ttl) return finish(expired);
    timer = setTimeout(() => navigator.locks.request(key, () => {
      const state = read();
      if (state === "done") close("A choice was already recorded in this browser.");
      else if (state) watch(state);
    }).catch(unavailable), remaining);
  }

  async function post(value) {
    const response = await fetch("/api/first-check", {
      method: "POST", headers: {"X-Spec-Probe": value}, credentials: "omit",
      referrerPolicy: "origin", mode: "same-origin", redirect: "error",
      cache: "no-store", signal: AbortSignal.timeout(12000)
    });
    if (!response.ok) throw Error("Reporting unavailable");
    return response.json();
  }
  function retry() {
    $("countTrial").textContent = "Retry confirmation";
    $("trialStatus").textContent = "We can’t tell whether it counted. Retry within five minutes using the same receipt.";
  }
  async function decide(yes) {
    let pending = read();
    if (pending === "done") return close("A choice was already recorded in this browser.");
    if (!yes) return finish(pending ? "No retry will be sent. The earlier confirmation may have counted." : "Skipped. No confirmation sent.");

    if (!pending) {
      // Check write access before contacting the server, even in read-only storage.
      store("done");
      const until = Date.now() + ttl;
      let reply;
      try {
        reply = await post("begin");
        if (reply?.closed === true) return close("The goal of 100 confirmations has already been reached.");
        if (!valid(reply?.ticket)) throw Error("Missing receipt");
      } catch {
        localStorage.removeItem(key);
        $("trialStatus").textContent = "No confirmation sent. You can try again.";
        return;
      }
      pending = {ticket: reply.ticket, until};
      store(JSON.stringify(pending));
    }
    watch(pending);
    if (finished) return;
    let result;
    try {
      result = await post(pending.ticket);
      if (typeof result?.counted !== "boolean" || typeof result.closed !== "boolean") throw Error("Missing status");
    } catch {
      retry();
      return;
    }
    finish(result.counted
      ? "Thanks! Your first check was counted." + (result.closed ? " We reached 100 confirmations." : "")
      : "No new confirmation was added. Your check may already have counted.");
  }

  async function choose(event) {
    if (!event.isTrusted || busy || finished || $("trial").hidden) return;
    const yes = event.currentTarget === $("countTrial");
    busy = true;
    $("countTrial").disabled = $("skipTrial").disabled = true;
    $("trialStatus").textContent = yes ? "Confirming…" : "";
    try { await navigator.locks.request(key, () => decide(yes)); }
    catch { unavailable(); }
    finally {
      busy = false;
      $("countTrial").disabled = $("skipTrial").disabled = false;
    }
  }

  // Discard stale receipts on the next visit if the page closed during a retry.
  const ready = navigator.locks.request(key, () => {
    const state = read();
    if (state && state !== "done") watch(state);
    return true;
  }).catch(() => false);
  globalThis.SpecTrial.completed = async () => {
    if (!(await ready) || busy || finished || !$("trial").hidden) return;
    try {
      const state = read();
      if (state === "done") return;
      if (state) retry();
      $("countTrial").onclick = $("skipTrial").onclick = choose;
      $("trial").hidden = false;
    } catch { unavailable(); }
  };
})();
