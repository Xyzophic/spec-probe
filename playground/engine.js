// Exhaustive byte contracts. Bit z is set exactly when result z is allowed.
// This parser interprets a tiny expression grammar, never JavaScript source.
(() => {
  "use strict";

  const width = 256;
  const one = Array.from({ length: width }, (_, z) => 1n << BigInt(z));
  const below = one.map(bit => bit - 1n);
  const all = (1n << 256n) - 1n;
  const aliases = new Map([["<=", "≤"], ["==", "≡"], ["&&", "×"], ["||", "⊎"]]);

  function isByte(n) {
    return Number.isInteger(n) && n >= 0 && n < width;
  }

  function values(mask) {
    if (typeof mask !== "bigint" || mask < 0n || mask > all) {
      throw new RangeError("Expected a 256-bit result mask.");
    }
    const outputs = [];
    for (let i = 0; i < width; ++i) {
      if (mask & one[i]) outputs.push(i);
    }
    return outputs;
  }

  // null represents the output variable. Other terms are natural numbers.
  function compare(a, op, b) {
    if (a === null && b === null) return op === "<" ? 0n : all;
    if (a === null || b === null) {
      const n = a === null ? b : a;
      if (op === "≡") return n < width ? one[n] : 0n;
      if (n >= width) return a === null ? all : 0n;
      const inclusive = a === null ? op === "≤" : op === "<";
      const prefix = inclusive ? below[n] | one[n] : below[n];
      return a === null ? prefix : all ^ prefix;
    }
    const holds = op === "≤" ? a <= b : op === "<" ? a < b : a === b;
    return holds ? all : 0n;
  }

  function parse(text) {
    if (typeof text !== "string") throw new TypeError("Enter a rule as text.");
    if (text.length > 2000 || [...text].length > 1000) {
      throw new RangeError("A rule can contain at most 1,000 characters.");
    }
    // Match Python whitespace, including its extra control separators and excluding BOM.
    const raw = text.match(/[A-Za-z_][A-Za-z0-9_.]*|[0-9]+|<=|==|&&|\|\||[^\p{White_Space}\x1c-\x1f]/gu) || [];
    if (raw.length > 160) throw new RangeError("A rule can contain at most 160 tokens.");
    const tokens = raw.map(t => aliases.get(t) || t);
    let index = 0;

    function error(message) {
      const token = raw[index];
      const location = token === undefined ? "the end" : "token " + (index + 1) + " (" + token.slice(0, 25) + ")";
      throw new SyntaxError(message + " at " + location + ".");
    }

    function take(...choices) {
      if (!choices.includes(tokens[index])) error("Expected " + choices.join(" or "));
      return tokens[index++];
    }

    function term() {
      if (/^[0-9]+$/.test(tokens[index])) {
        // Keep comparisons between arbitrary decimal literals exact.
        const literal = BigInt(tokens[index++]);
        const n = literal < 256n ? Number(literal) : literal;
        return () => n;
      }
      const name = take("x", "y", "result", "specs.larger");
      if (name === "x") return x => x;
      if (name === "y") return (_, y) => y;
      if (name === "result") return () => null;
      take("x");
      take("y");
      return Math.max;
    }

    function expression() {
      if (tokens[index] === "(") {
        take("(");
        const left = expression();
        take(")");
        if (tokens[index] !== "×" && tokens[index] !== "⊎") return left;
        const op = take("×", "⊎");
        take("(");
        const right = expression();
        take(")");
        return op === "×" ? (x, y) => left(x, y) & right(x, y)
                          : (x, y) => left(x, y) | right(x, y);
      }
      const a = term();
      const op = take("≤", "<", "≡");
      const b = term();
      return (x, y) => compare(a(x, y), op, b(x, y));
    }

    const wrapped = tokens[index] === "ensures";
    if (wrapped) {
      take("ensures");
      take("{");
    }
    const rule = expression();
    if (wrapped) take("}");
    if (index < tokens.length) {
      if (tokens[index] === "×" || tokens[index] === "⊎") {
        error("Wrap each side of AND or OR in parentheses");
      }
      error("Unexpected extra text");
    }
    return (x, y) => {
      if (!isByte(x) || !isByte(y)) throw new RangeError("Use whole inputs from 0 through 255.");
      return rule(x, y);
    };
  }

  function check(draftText, expectedText) {
    const draft = parse(draftText);
    const expected = parse(expectedText);
    const total = width * width;
    const grid = new Uint8Array(total);
    let first = null;
    let changed = 0, added = 0, removed = 0, ambiguous = 0, impossible = 0;
    for (let x = 0; x < width; ++x) {
      for (let y = 0; y < width; ++y) {
        const a = draft(x, y);
        const b = expected(x, y);
        if (!a) ++impossible;
        else if (a & (a - 1n)) ++ambiguous;
        if (a === b) continue;
        ++changed;
        if (!first) first = { x, y, actual: values(a), expected: values(b) };
        // A replacement counts once as changed, once as added and once as removed.
        const i = x * width + y;
        if (a & ~b) { grid[i] |= 1; ++added; }
        if (b & ~a) { grid[i] |= 2; ++removed; }
      }
    }
    return { total, changed, added, removed, ambiguous, impossible, first, grid };
  }

  globalThis.ProbeEngine = Object.freeze({ parse, check, values });
})();
