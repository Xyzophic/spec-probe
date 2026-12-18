"""Compare a finite behavior table with a relation and find questions for its owner."""
from hashlib import sha256

from spec_probe import ALL, parse
from .model import SIZE, formula, infer, pairs


def simple_choices(x, y):
    return (x, y, min(x, y), max(x, y), 0, 1, 255)


CHOICES = ("x", "y", "min(x, y)", "max(x, y)", "0", "1", "255")


def analyze(outputs, numbers, clause):
    candidate = infer(outputs, numbers)
    learned = "ensures { " + formula(candidate) + " }"
    return candidate, compare(outputs, clause, learned, parse(learned))


def compare(outputs, clause, learned, replay):
    """Replay a candidate relation, then compare outputs with the independent rule."""
    if not isinstance(outputs, bytes) or len(outputs) != SIZE:
        raise ValueError("Expected one byte per input pair")
    if (learned is None) != (replay is None):
        raise ValueError("An inferred rule must have a replay function")
    allowed = parse(clause) if clause is not None else lambda x, y: ALL
    counts = dict(unconstrained=0, ambiguous=0, impossible=0, violations=0)
    alternatives = set(range(len(CHOICES)))
    evidence = {}
    for i, (x, y) in enumerate(pairs()):
        z = outputs[i]
        if replay is not None and replay(x, y) != 1 << z:
            raise ValueError(f"Inferred clause failed to reproduce the body at {(x, y)}")
        mask = allowed(x, y)
        n = mask.bit_count()
        counts["unconstrained"] += mask == ALL
        counts["ambiguous"] += n > 1
        counts["impossible"] += not n
        conflict = n > 0 and not mask & (1 << z)
        counts["violations"] += conflict
        options = simple_choices(x, y)
        for k in tuple(alternatives):
            if not mask & (1 << options[k]):
                alternatives.remove(k)
        if not n:
            evidence.setdefault("impossible", (x, y, z, mask))
        elif conflict:
            evidence.setdefault("violation", (x, y, z, mask))
        # Pick a pair where the body and at least one other result are allowed.
        # Prefer three different choices that separate the inputs from zero.
        elif n > 1:
            score = (min(n, 3), len({0, x, y}), -max(x, y), -x, -y)
            if "ambiguity" not in evidence or score > best_score:
                best_score = score
                evidence["ambiguity"] = (x, y, z, mask)

    questions = []
    for kind in ("impossible", "violation", "ambiguity"):
        if kind not in evidence:
            continue
        x, y, z, mask = evidence[kind]
        options = simple_choices(x, y)
        # These policies are valid across the entire domain. Local examples below
        # can be shown even when a contradiction rules out every total policy.
        policies = {CHOICES[k]: options[k] for k in sorted(alternatives)}
        examples = sorted(set(policies.values()) | {n for n in (z, x, y) if mask & (1 << n)})
        remaining = mask
        for n in examples:
            remaining ^= 1 << n
        if remaining and (len(examples) < 2 or kind == "violation"):
            examples.append((remaining & -remaining).bit_length() - 1)
        questions.append(dict(kind=kind, inputs=[x, y], observed=z, allowed_count=mask.bit_count(),
                              allowed_examples=sorted(examples), policies=policies))

    # Even agreement cannot establish intent. Show a small change in an input
    # that affects the answer, or a sample of an apparently constant function.
    if not questions:
        i = next((i for i, z in enumerate(outputs) if z != outputs[0]), 0)
        samples = sorted({0, i})
        questions.append(dict(kind="confirm", samples=[
            dict(inputs=list(divmod(j, 256)), observed=outputs[j]) for j in samples]))

    compatible = not (counts["violations"] or counts["impossible"])
    if not compatible:
        status = "conflict"
    elif clause is None:
        status = "unspecified"
    elif counts["ambiguous"]:
        status = "flexible"
    else:
        status = "exact"
    return dict(
        input_pairs=SIZE, outputs_sha256=sha256(outputs).hexdigest(), counts=counts,
        status=status, inferred=learned, review=questions,
        valid_simple_policies=[CHOICES[k] for k in sorted(alternatives)],
    )
