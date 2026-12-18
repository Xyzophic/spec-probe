"""Find and concretely replay counterexamples to bounded integer models."""
from functools import lru_cache
from hashlib import sha256
import json
import keyword
import re

from .expressions import Expression

FIELDS = {"name", "bits", "inputs", "before", "after", "ensures", "change"}
OPTIONAL = {"requires", "prior_ensures"}
RESERVED = {"result", "before", "after", "min", "max", "abs", "wrap", "saturate"}
VIOLATIONS = ("before_violation", "after_violation", "change_violation")


def _unique(pairs):
    fields = {}
    for key, val in pairs:
        if key in fields:
            raise ValueError(f"Duplicate field {key!r}")
        fields[key] = val
    return fields


def load(path):
    with path.open("rb") as stream:
        data = stream.read(32769)
    if len(data) > 32768:
        raise ValueError("Model exceeds 32 KiB")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError("Excessive JSON nesting") from exc


def _canonical(case):
    return json.dumps(case, sort_keys=True, separators=(",", ":"), allow_nan=False)


class Model:
    def __init__(self, case):
        if not isinstance(case, dict) or not FIELDS <= set(case) <= FIELDS | OPTIONAL:
            raise ValueError("Expected name, bits, inputs, before, after, ensures and change. "
                             "Only requires and prior_ensures are optional.")
        if not isinstance(case["name"], str) or not re.fullmatch(r"[ -~]{1,120}", case["name"]):
            raise ValueError("Expected a short printable ASCII name")
        bits, names = case["bits"], case["inputs"]
        if type(bits) is not int or bits not in (8, 16, 32, 64):
            raise ValueError("Expected 8, 16, 32 or 64 bits")
        if (not isinstance(names, list) or not 1 <= len(names) <= 6 or
                any(not isinstance(n, str) or not re.fullmatch("[a-z][a-z0-9_]{0,31}", n)
                    or keyword.iskeyword(n) or n in RESERVED for n in names)
                or len(set(names)) != len(names)):
            raise ValueError("Expected one to six distinct lowercase input names")
        self.inputs = tuple(names)
        self.limit = 2 ** bits

        def parse(field, extra=(), boolean=True):
            try:
                return Expression(case.get(field, "True"), set(names).union(extra), bits,
                                  boolean=boolean)
            except ValueError as exc:
                raise ValueError(f"Invalid {field}. {exc}") from exc

        self.requires = parse("requires")
        self.before = parse("before", boolean=False)
        self.after = parse("after", boolean=False)
        self.ensures = parse("ensures", ["result"])
        self.prior = parse("prior_ensures", ["result"]) if "prior_ensures" in case else self.ensures
        self.change = parse("change", ["before", "after"])

    def concrete(self, inputs):
        if (not isinstance(inputs, dict) or set(inputs) != set(self.inputs)
                or any(type(n) is not int or not 0 <= n < self.limit for n in inputs.values())
                or not self.requires.concrete(inputs)):
            raise ValueError("Inputs outside the modeled domain")
        return self.before.concrete(inputs), self.after.concrete(inputs)

    def verify(self, query, witness):
        """Check satisfiable models in Python with no calls into the solver."""
        env = witness["inputs"]
        a, b = self.concrete(env)
        if any(type(witness[k]) is not int for k in ("before", "after")) or (
                a, b) != (witness["before"], witness["after"]):
            return False

        def permits(expr, n):
            return (type(n) is int and 0 <= n < self.limit and
                    expr.concrete(dict(env, result=n)))

        if query == "domain":
            return True
        if query == "before_violation":
            return not permits(self.prior, a)
        if query == "after_violation":
            return not permits(self.ensures, b)
        if query == "change_violation":
            return not self.change.concrete(dict(env, before=a, after=b))
        if query == "difference":
            return a != b and permits(self.prior, a) and permits(self.ensures, b)
        if query == "ambiguity":
            lo, hi = witness["options"]
            return lo < hi and permits(self.ensures, lo) and permits(self.ensures, hi)
        if query in ("added_output", "removed_output"):
            old = permits(self.prior, witness["result"])
            new = permits(self.ensures, witness["result"])
            return (new and not old) if query == "added_output" else (old and not new)
        raise ValueError("Unknown query")

    def encode(self, z3):
        # Internal variable names never come from user-supplied SMT text.
        env = {name: z3.Int(f"input_{name}") for name in self.inputs}
        def bounded(n):
            return z3.And(n >= 0, n < self.limit)

        def permits(expr, n):
            return z3.And(bounded(n), expr.symbolic(dict(env, result=n)))

        domain = z3.And(*[bounded(v) for v in env.values()], self.requires.symbolic(env))
        a, b = self.before.symbolic(env), self.after.symbolic(env)
        ok_a, ok_b = permits(self.prior, a), permits(self.ensures, b)
        lo, hi = z3.Ints("option_lo option_hi")
        queries = {
            "domain": z3.BoolVal(True),
            "before_violation": z3.Not(ok_a),
            "after_violation": z3.Not(ok_b),
            "change_violation": z3.Not(self.change.symbolic(dict(env, before=a, after=b))),
            "difference": z3.And(ok_a, ok_b, a != b),
            "ambiguity": z3.And(lo < hi, permits(self.ensures, lo), permits(self.ensures, hi)),
        }
        if self.prior is not self.ensures:
            old, new = permits(self.prior, lo), permits(self.ensures, lo)
            queries.update(added_output=z3.And(new, z3.Not(old)),
                           removed_output=z3.And(old, z3.Not(new)))
        return env, (a, b, lo, hi), domain, queries


@lru_cache(maxsize=64)
def _model(encoded):
    return Model(json.loads(encoded))


def evaluate_pair(case, inputs):
    """Replay a pair without requiring the optional solver."""
    return _model(_canonical(case)).concrete(inputs)


def _solve(solver, z3, model, name, env, terms):
    verdict = solver.check()
    if verdict == z3.unknown:
        return dict(status="unknown", reason=solver.reason_unknown())
    if verdict == z3.unsat:
        return dict(status="unsat")
    solution = solver.model()

    def value(term):
        return solution.eval(term, model_completion=True).as_long()

    a, b, lo, hi = terms
    row = dict(inputs={k: value(v) for k, v in env.items()}, before=value(a), after=value(b))
    if name == "ambiguity":
        row["options"] = [value(lo), value(hi)]
    elif name in ("added_output", "removed_output"):
        row["result"] = value(lo)
    if not model.verify(name, row):
        raise RuntimeError(f"Concrete replay disagreed with solver on {name}")
    return dict(status="sat", witness=row)


def analyze(case, timeout_ms=5000, *, smt2=None):
    """Return facts about the supplied mathematical models, never a source proof."""
    if type(timeout_ms) is not int or not 1 <= timeout_ms <= 120000:
        raise ValueError("Expected 1 through 120000 milliseconds per query")
    model = Model(case)
    import z3

    env, terms, domain, queries = model.encode(z3)
    answers = {}
    for name, prop in queries.items():
        solver = z3.Solver()
        solver.set(timeout=timeout_ms)
        solver.add(domain, prop)
        if smt2 is not None:
            smt2[name] = solver.sexpr() + "(check-sat)\n"
        answers[name] = _solve(solver, z3, model, name, env, terms)
    statuses = {name: row["status"] for name, row in answers.items()}
    if statuses["domain"] == "unsat":
        status = "vacuous"
    elif any(statuses[k] == "sat" for k in VIOLATIONS):
        status = "fail"
    elif "unknown" in statuses.values():
        status = "unknown"
    else:
        status = "pass"
    return dict(name=case["name"], model_sha256=sha256(_canonical(case).encode()).hexdigest(),
                solver=f"Z3 {z3.get_version_string()}", timeout_ms=timeout_ms, status=status,
                scope="Bounded integer models only. Satisfiable witnesses replayed in Python.",
                queries=answers)
