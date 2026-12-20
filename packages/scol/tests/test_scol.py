import unittest
from itertools import product
from pathlib import Path
from scol import DEMO, compile_review, compile_expr, evaluate, unique


class Contracts(unittest.TestCase):
    def test_demo(self):
        self.assertEqual(Path("examples/payment.scol").read_text(), DEMO)
        self.assertEqual(compile_review(DEMO).verify(),
                         dict(status="verified", states=16, allowed=3))

    def test_oracle(self):
        review = compile_review(DEMO)
        for v, d, l, a in product((False, True), repeat=4):
            facts = dict(verified=v, delegated=d, low_value=l, dual_approval=a)
            self.assertEqual(review.check(facts)["status"] == "allow", v and d and (l or a))

    def test_witness(self):
        review = compile_review(Path("examples/broken.scol").read_text())
        result = review.verify()
        self.assertEqual(result["rule"], "ensure")
        self.assertEqual(review.check(result["counterexample"])["status"], "violation")

    def test_evidence(self):
        result = compile_review(DEMO.replace("record = verified", "record = not verified")).verify()
        self.assertEqual(result["rule"], "prove")

    def test_unreachable(self):
        self.assertEqual(compile_review(DEMO + "require not verified").verify()["status"], "unreachable")

    def test_syntax(self):
        for expr in ("a or", "(a", "a)", "()", "a b", "a && b", "not", "f(a)", "a.b"):
            with self.assertRaises(ValueError):
                compile_expr(expr)

    def test_logic(self):
        for a, b, c in product((False, True), repeat=3):
            env = dict(a=a, b=b, c=c)
            self.assertEqual(evaluate(compile_expr("a or not b and c"), env), a or not b and c)
            self.assertEqual(evaluate(compile_expr("not not (a or b) and c"), env), (a or b) and c)

    def test_type_errors(self):
        for extra in ("set record = verified", "require record", "set x = record",
                      "permit typo", "set verified = delegated", "unknown a"):
            with self.assertRaises(ValueError):
                compile_review(DEMO + extra)

    def test_closed_inputs(self):
        review = compile_review(DEMO)
        facts = dict.fromkeys(review.inputs, True)
        for bad in ({}, dict(facts, verified=1), dict(facts, record=True)):
            with self.assertRaises(ValueError):
                review.check(bad)
        with self.assertRaises(ValueError):
            unique([("x", True), ("x", False)])

    def test_limit(self):
        names = [f"x{i}" for i in range(17)]
        with self.assertRaisesRegex(ValueError, "16 Boolean"):
            compile_review("review X\ninput " + " ".join(names) + "\nrequire " +
                           " or ".join(names) + "\npermit x0\nensure x0")
