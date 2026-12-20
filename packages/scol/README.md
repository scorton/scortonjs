# SCOL · Scorton Control Language

A small Boolean contract language for reviewing human and agent decisions.
Inspired by [Rattle](https://github.com/anthropics/rattle) contracts.
This independent research preview uses exhaustive finite checking in Python.
No runtime dependencies. No Rust toolchain required.

## Start

With Python 3.10+, pipx and Git installed, run

```sh
pipx install 'git+https://github.com/scorton/scortonjs.git@scol-preview#subdirectory=packages/scol'
scol demo
scol init
scol verify payment.scol
scol check payment.scol '{"verified":true,"delegated":true,"low_value":false,"dual_approval":false}'
```

The demo verifies all 16 states, of which 3 permit payment. The last command
denies the payment and exits 1. Use `pipx uninstall scorton-scol` to remove.
From this directory you can also run `python3 scol.py demo` directly or
`python3 -m pip install .` inside a virtual environment.

## Write a review

```scol
review Payment
input verified delegated low_value dual_approval
require verified and delegated
permit low_value or dual_approval
set record = verified
ensure low_value or dual_approval
prove record and delegated
```

One statement per line. Use # for comments. Declare the review and all
inputs first. Names are case-sensitive ASCII identifiers. Use parentheses,
then operators in descending precedence of not, and, or. Every input must be
used. At least one require, permit and ensure is mandatory.
Each set defines a unique Boolean output from inputs alone.
Only ensure and prove may read outputs. Repeated clauses are conjunctive.
The checker executes phases in the order shown regardless of rule order.

## Formal model and limits

For each Boolean assignment x let G be the conjunction of all require and
permit expressions. Let F(x) be the simultaneous set assignments and Q the
conjunction of ensure and prove evaluated on x and F(x). Verification checks

    (exists x. G(x)) AND (forall x. G(x) implies Q(x, F(x)))

Enumeration visits every assignment once. A failed implication returns the
first reproducible counterexample. An empty permitted set yields unreachable.
Try `scol verify examples/broken.scol` to see why allowing any verified user
can violate the approval rule. The checker caps inputs at 16 (65,536 states),
rules at 64 and each expression at 128 tokens. Cost grows exponentially.

`check` evaluates one complete JSON object of Boolean inputs. Exit 0 means
allow or verified, 1 means deny, violation or unreachable, 2 means invalid
input or usage. Only allow on an explicit successful decision. Output may
contain sensitive facts.

The example models record as a flag. It never writes an audit log. A prove
clause checks an assertion, without authenticating evidence. The caller must
establish facts, enforce decisions and verify real side effects. The compiler
and evaluator are trusted and have no machine-checked correctness proof.
This is a single-step model without time, concurrency or numeric reasoning.

## Python library

```python
from scol import compile_review, DEMO

review = compile_review(DEMO)
print(review.verify())
print(review.check(dict(verified=True, delegated=True,
                        low_value=False, dual_approval=True)))
```

Run `python3 -m unittest discover -s tests -v` from this directory.
