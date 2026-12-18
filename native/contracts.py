"""Bring the two demo clauses into scope as AnTT predicates."""
import re

from rattle_probe import declaration, strip_comments
from spec_probe import parse


def predicate(name, source):
    left, right, expression = declaration(strip_comments(source.decode("utf-8")), "max")
    if (left, right) != ("left", "right"):
        raise ValueError("Expected the max demo's two parameters in order")
    body = " ".join(expression.split())
    # Validate the supported grammar, then copy the expression itself. AnTT
    # parses its own propositions independently of the output-set engine.
    variables = {"left": "x", "right": "y", "result": "result"}

    def alias(match):
        if match[0] not in variables:
            raise ValueError(f"Unknown variable {match[0]}")
        return variables[match[0]]

    parse("ensures { " + re.sub(r"[A-Za-z_][A-Za-z_0-9.]*", alias, body) + " }")
    return (f"abbrev pub {name} : ℕ → ℕ → ℕ → Type 0\n"
            f"{name} left right result = {body}\n")


def render(exact, loose):
    return ("from Prim.Native.Nat use ℕ, ◌≤◌\n"
            "from std.Logic use ◌⊎◌\n"
            "from std.Path use ◌≡◌\n\n" +
            predicate("exact", exact) + "\n" + predicate("loose", loose))
