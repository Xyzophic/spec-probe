"""Strict, non-executing reader for a single two-byte Rattle function."""
from dataclasses import dataclass
import re

from rattle_probe import NAME, strip_comments
from spec_probe import parse
from .model import Branch, OPS, Test, evaluate, pairs


HEADER = re.compile(
    rf"\s*(?P<attrs>(?:#\[\s*(?:total|inline)\s*\]\s*)*)"
    rf"(?:pub\s+)?fn\s+({NAME})\s*\(\s*({NAME})\s*:\s*u8\s*,\s*"
    rf"({NAME})\s*:\s*u8\s*,?\s*\)\s*->\s*u8\b\s*"
    r"(?:ensures\s*\{([^{}]+)\}\s*)?\{(.*)\}\s*", re.S)
TOKEN = re.compile(r"[A-Za-z_][A-Za-z_0-9]*|[0-9]+|<=|>=|==|!=|\S")
RESERVED = set(("if else fn return let mut pub impl type trait self Self true false "
                "match while for loop u8 result specs _ const static as use mod in "
                "crate super enum struct break continue unsafe ref move async await "
                "abstract become box do dyn ensures extern final gen ghost macro override "
                "priv requires try typeof unsized virtual where yield").split())
FORBIDDEN = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2066-\u2069]|\r(?!\n)"
)


@dataclass(frozen=True)
class Function:
    name: str
    parameters: tuple[str, str]
    total: bool
    clause: str | None
    body: Branch | str
    numbers: frozenset[int]

    def observations(self):
        return bytes(evaluate(self.body, x, y) for x, y in pairs())

    def display(self, text):
        names = dict(zip(("x", "y"), self.parameters))
        return re.sub(r"\b[xy]\b", lambda m: names[m[0]], text)


def read(source: bytes):
    if len(source) > 4096:
        raise ValueError("Discovery supports at most 4,096 bytes per file")
    original = source.decode("utf-8")
    if FORBIDDEN.search(original):
        raise ValueError("Unsupported control or direction character in source")
    text = strip_comments(original)
    if any(c.isspace() and c not in " \t\n\r" for c in text):
        raise ValueError("Expected ordinary spaces, tabs or newlines")
    header = HEADER.fullmatch(text)
    if not header:
        raise ValueError("Expected one fn with two u8 inputs, a u8 result and at most one ensures")
    attrs, name, first, second, rule, body = header.groups()
    if first == second or {first, second, name} & RESERVED:
        raise ValueError("Expected distinct parameters and plain unreserved names")
    if attrs.count("total") > 1 or attrs.count("inline") > 1:
        raise ValueError("Duplicate attributes")
    aliases = {first: "x", second: "y"}

    def rename(match):
        term = match[0]
        if term == "result":
            return term
        if term not in aliases:
            raise ValueError(f"Unexpected name {term!r} in ensures")
        return aliases[term]

    clause = None
    if rule is not None:
        if rule != original[header.start(5):header.end(5)]:
            raise ValueError("Comments inside ensures are outside the discovery grammar")
        if re.search(r"(?<![\s(])[<≤≡×⊎]|[<≤≡×⊎](?![\s)])", rule):
            raise ValueError("Use spaces around AnTT operators")
        mapped = re.sub(r"[A-Za-z_][A-Za-z_0-9.]*", rename, rule)
        clause = "ensures { " + " ".join(mapped.split()) + " }"
        parse(clause)  # Reject unsupported constraints before inspecting the body.

    tokens = iter(TOKEN.findall(body))
    numbers = set()

    def take(*choices):
        token = next(tokens, None)
        if token is None or (choices and token not in choices):
            raise ValueError(f"Expected {' or '.join(choices) or 'expression'}, got {token!r}")
        return token

    def term(word):
        if word in aliases:
            return aliases[word]
        if re.fullmatch(r"0|[1-9][0-9]{0,2}", word) and int(word) <= 255:
            numbers.add(int(word))
            return word
        raise ValueError(f"Expected an argument or byte literal, got {word!r}")

    def expr(depth):
        token = take()
        if token != "if":
            return term(token)
        if depth == 2:
            raise ValueError("At most two nested conditionals are supported")
        test = Test(term(take()), take(*OPS), term(take()))
        take("{")
        yes = expr(depth + 1)
        take("}")
        take("else")
        take("{")
        no = expr(depth + 1)
        take("}")
        return Branch(test, yes, no)

    tree = expr(0)
    if next(tokens, None) is not None:
        raise ValueError("Extra source after the expression")
    return Function(name, (first, second), "total" in attrs, clause, tree, frozenset(numbers))
