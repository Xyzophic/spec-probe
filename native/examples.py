"""Render the curated policy questions as closed AnTT proof obligations."""

from spec_probe import BYTE, parse


def proposition(rule):
    # Check the entire clause before splicing it into an AnTT declaration.
    # Preserve its original grouping and Unicode operators. The one helper in
    # the fixtures is interpreted as mathematical maximum, as in spec_probe.
    parse(rule)
    body = rule.split("{", 1)[1].rsplit("}", 1)[0]
    return " ".join(body.split()).replace("specs.larger", "max")


def membership(ranges):
    """A disjunction of closed intervals, including the empty set."""
    groups = []
    for low, high in ranges:
        if not all(type(n) is int and n in BYTE for n in (low, high)) or low > high:
            raise ValueError("Invalid byte interval")
        if low == high:
            groups.append(f"(result ≡ {low})")
        else:
            groups.append(f"(({low} ≤ result) × (result ≤ {high}))")
    return " ⊎ ".join(groups) or "⊥"


def render(cases):
    """Each theorem ranges over *all* byte results at one fixed input pair."""
    if [case["id"] for case in cases] != [f"{i:02}" for i in range(1, 21)]:
        raise ValueError("Expected the ordered cases 01 through 20")
    lines = [
        "from Prim.Native.Nat use max, ℕ, ◌<◌, ◌≤◌",
        "from std.Logic use ◌⊎◌, ◌↔◌",
        "from std.Path use ◌≡◌",
    ]
    for case in cases:
        x, y = case["example"]
        if not all(type(n) is int and n in BYTE for n in (x, y)):
            raise ValueError("Expected a byte pair")
        for key, expected in (("rule", "allowed"), ("baseline", "reference")):
            name = f"case_{case['id']}_{key}"
            interval = membership(case["expected"][f"example_{expected}_ranges"])
            formula = proposition(case[key])
            lines += [
                "",
                f"abbrev pub {name} : ℕ → ℕ → ℕ → Type 0",
                f"{name} x y result = {formula}",
                f"pub {name}_range : (result : ℕ) → result < 256 →",
                f"    ({name} {x} {y} result) ↔ ({interval})",
                f"{name}_range result bound = grind_qf",
            ]
    return "\n".join(lines) + "\n"
