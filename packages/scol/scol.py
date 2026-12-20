"""SCOL v0.1. Boolean contracts and exhaustive verification."""
import argparse
import json
import re
from dataclasses import dataclass
from itertools import product
from pathlib import Path

DEMO = """review Payment
input verified delegated low_value dual_approval
require verified and delegated
permit low_value or dual_approval
set record = verified
ensure low_value or dual_approval
prove record and delegated
"""
NAME = r"[a-zA-Z_][a-zA-Z_0-9]*"
OPS = {"or": 1, "and": 2, "not": 3}


def compile_expr(source):
    """Compile to postfix without executing user code."""
    tokens = re.findall(NAME + r"|[^\s]", source)
    if not 1 <= len(tokens) <= 128:
        raise ValueError("expected 1 to 128 tokens per expression")
    out, stack, need = [], [], True
    for t in tokens:
        if need:
            if t in ("not", "("):
                stack.append(t)
            elif re.fullmatch(NAME, t) and t not in OPS:
                out.append(t)
                need = False
            else:
                raise ValueError("expected fact before " + t)
        elif t == ")":
            while stack and stack[-1] != "(":
                out.append(stack.pop())
            if not stack:
                raise ValueError("unexpected )")
            stack.pop()
        elif t in ("and", "or"):
            while stack and OPS.get(stack[-1], 0) >= OPS[t]:
                out.append(stack.pop())
            stack.append(t)
            need = True
        else:
            raise ValueError("expected operator before " + t)
    if need or "(" in stack:
        raise ValueError("incomplete expression")
    return tuple(out + stack[::-1])


def evaluate(code, env):
    values = []
    for t in code:
        if t == "not":
            values.append(not values.pop())
        elif t in ("and", "or"):
            b, a = values.pop(), values.pop()
            values.append(a and b if t == "and" else a or b)
        else:
            values.append(env[t])
    return values[0]


@dataclass(frozen=True)
class Review:
    name: str
    inputs: tuple
    rules: tuple

    def check(self, facts):
        if set(facts) != set(self.inputs) or any(type(v) is not bool for v in facts.values()):
            raise ValueError("supply exactly these Boolean facts: " + ", ".join(self.inputs))
        env = dict(facts)
        for phase in ("require", "permit", "set", "ensure", "prove"):
            for kind, target, code, line in self.rules:
                if phase != kind:
                    continue
                value = evaluate(code, env)
                if kind == "set":
                    env[target] = value
                elif not value:
                    return {"status": "deny" if kind in ("require", "permit") else "violation",
                            "rule": kind, "line": line, "state": env}
        return {"status": "allow", "state": env}

    def verify(self):
        allowed = 0
        for bits in product((False, True), repeat=len(self.inputs)):
            facts = dict(zip(self.inputs, bits))
            result = self.check(facts)
            if result["status"] == "violation":
                return dict(result, counterexample=facts)
            allowed += result["status"] == "allow"
        return {"status": "verified" if allowed else "unreachable",
                "states": 2 ** len(self.inputs), "allowed": allowed}


def compile_review(source):
    rows = [(i, s.split("#", 1)[0].strip()) for i, s in enumerate(source.splitlines(), 1)]
    rows = [(i, s) for i, s in rows if s]
    if not rows or not re.fullmatch(r"review\s+" + NAME, rows[0][1]):
        raise ValueError("expected review Name")
    if len(rows) > 66:
        raise ValueError("maximum 64 rules")
    rules, outputs, inputs = [], set(), set()
    if len(rows) < 2 or not rows[1][1].startswith("input "):
        raise ValueError("expected input declaration")
    declared = rows[1][1].split()[1:]
    if len(set(declared)) != len(declared) or any(t in OPS or not re.fullmatch(NAME, t) for t in declared):
        raise ValueError("invalid or duplicate input")
    for i, row in rows[2:]:
        try:
            match = re.fullmatch(r"(require|permit|ensure|prove|set)\s+(.+)", row)
            if not match:
                raise ValueError("unknown or empty rule")
            kind, expr = match.groups()
            target = None
            if kind == "set":
                target, _, expr = expr.partition("=")
                target = target.strip()
                if not re.fullmatch(NAME, target) or target in OPS or target in outputs:
                    raise ValueError("invalid or duplicate output")
                outputs.add(target)
            rules.append((kind, target, compile_expr(expr), i))
        except ValueError as exc:
            raise ValueError(f"line {i}: {exc}") from exc
    kinds = {r[0] for r in rules}
    if not {"require", "permit", "ensure"} <= kinds:
        raise ValueError("require, permit and ensure are mandatory")
    for kind, _, code, i in rules:
        names = set(code).difference(OPS)
        if kind in ("require", "permit", "set") and names & outputs:
            raise ValueError(f"line {i}: outputs only readable in ensure/prove")
        inputs.update(names - outputs)
    if inputs != set(declared) or outputs.intersection(declared):
        raise ValueError("undeclared, shadowed or unused facts: " + ", ".join(sorted(inputs ^ set(declared))))
    if len(inputs) > 16:
        raise ValueError("maximum 16 Boolean inputs")
    return Review(rows[0][1].split()[1], tuple(sorted(inputs)), tuple(rules))


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate fact")
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(prog="scol")
    parser.add_argument("--version", action="version", version="SCOL 0.1.0")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    sub.add_parser("init").add_argument("file", nargs="?", default="payment.scol")
    sub.add_parser("verify").add_argument("file")
    check = sub.add_parser("check")
    check.add_argument("file")
    check.add_argument("facts", help="JSON object")
    args = parser.parse_args()
    try:
        if args.command == "init":
            with Path(args.file).open("x", encoding="utf8") as f:
                f.write(DEMO)
            return 0
        review = compile_review(DEMO if args.command == "demo" else Path(args.file).read_text(encoding="utf8"))
        if args.command == "check":
            facts = json.loads(args.facts, object_pairs_hook=unique)
            if not isinstance(facts, dict):
                raise ValueError("expected JSON object")
            result = review.check(facts)
        else:
            result = review.verify()
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] in ("verified", "allow") else 1


if __name__ == "__main__":
    raise SystemExit(main())
