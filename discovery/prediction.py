"""Turn the learned decision tree into a closed AnTT proof problem."""
from .model import formula
from .rattle import read


def expression(tree):
    if isinstance(tree, str):
        return tree
    cond = tree.test
    compare = {"==": "eqb", "<": "ltb"}[cond.op]
    return (f"(cond ({compare} {cond.left} {cond.right}) "
            f"{expression(tree.yes)} {expression(tree.no)})")


def render(source, candidate, report):
    """Emit only names in our grammar, using canonical x and y internally."""
    fn = read(source)
    learned = formula(candidate)
    if report["inferred"] != fn.display("ensures { " + learned + " }"):
        raise ValueError("The rendered rule differs from the inferred rule")
    proof = f"""from Prim.Native.Nat use ℕ, ◌<◌, ◌≤◌
from native.Bool use ltb, eqb
from std.Bool use cond
from std.Logic use ◌⊎◌, ◌↔◌
from std.Path use ◌≡◌

abbrev pub predict : ℕ → ℕ → ℕ
predict x y = {expression(candidate)}

abbrev pub inferred : ℕ → ℕ → ℕ → Type 0
inferred x y result = {learned}

pub characterizes : (x y z : ℕ) → (inferred x y z) ↔ (z ≡ predict x y)
characterizes x y z = grind_qf
"""
    names = []
    if fn.clause:
        proof += f"""
abbrev pub declared : ℕ → ℕ → ℕ → Type 0
declared x y result = {fn.clause.removeprefix("ensures { ").removesuffix(" }")}
"""
        if report["status"] != "conflict":
            proof += """
pub conforms : (x y : ℕ) → x < 256 → y < 256 → declared x y (predict x y)
conforms x y hx hy = grind_qf
"""
            names.append("Prediction.conforms")
        for row in report["review"]:
            if row["kind"] == "confirm":
                continue
            x, y = row["inputs"]
            kind = row["kind"]
            if kind == "impossible":
                statement = f"(z : ℕ) → z < 256 → ¬ (declared {x} {y} z)"
                args = " z hz"
            else:
                z = next(n for n in row["allowed_examples"] if n != row["observed"])
                actual = f"predict {x} {y}"
                condition = (f"¬ (declared {x} {y} ({actual}))" if kind == "violation"
                             else f"declared {x} {y} ({actual})")
                statement = f"({condition}) × declared {x} {y} {z} × (¬ ({actual} ≡ {z}))"
                args = ""
            proof += f"\npub {kind} : {statement}\n{kind}{args} = grind_qf\n"
            names.append("Prediction." + kind)
    return proof, tuple(names)
