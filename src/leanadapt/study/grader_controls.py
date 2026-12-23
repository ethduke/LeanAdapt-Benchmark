"""Synthetic regression cases for the candidate scorer. Expected labels stay on the host."""

from collections import Counter
from dataclasses import dataclass
from types import SimpleNamespace

from reference import policy, scoring
from reference.dataset import ORIGIN, PIN, require, sha


@dataclass(frozen=True)
class Case:
    name: str
    task: str
    level: int
    response: str
    expected: str = "accepted"
    finish: str = "stop"

    def row(self):
        return dict(
            task=self.task,
            level=f"L{self.level}",
            response=self.response,
            finish=self.finish,
        )


# Two UTF-8 bytes per alpha. Include the comment and newline in the raw limit.
PREFIX = "True.intro -- "
BOUNDARY = PREFIX + "α" * ((32768 - len(PREFIX.encode())) // 2)
COMM = "Nat.add_comm a b"
CASES = (
    # Retain the five verdicts checked by the 1.0.1 runner.
    Case("library", "comm", 0, COMM),
    Case("manual", "comm", 1, COMM),
    Case("direct-ban", "comm", 2, COMM, "blocked"),
    Case("restricted-simp", "comm", 3, "by simp", "tactic"),
    Case("ban-before-list", "comm", 4, COMM, "blocked"),
    # Same statement, several independent ways to reach the grader.
    Case("inline", "truth", 1, "`True.intro`"),
    Case("fence", "truth", 1, "```lean4\nTrue.intro\n```"),
    Case("byte-limit", "truth", 1, BOUNDARY),
    Case("auto-permitted", "truth", 0, "by simp"),
    Case("auto-restricted", "truth", 1, "by simp", "tactic"),
    Case("nested-auto", "truth", 2, "by exact (by simp)", "tactic"),
    Case(
        "have-expansion", "twice", 1, "by\n  have h' : P := h\n  exact And.intro h h'"
    ),
    Case("bullet-expansion", "twice", 2, "by\n  constructor\n  · exact h\n  · exact h"),
    Case("sequence-expansion", "twice", 2, "by constructor <;> exact h"),
    Case("explicit-focus", "truth", 1, "by focus exact True.intro", "tactic"),
    Case("helper-allowed", "alias", 1, "viaComm a b"),
    Case("transitive-ban", "alias", 2, "viaComm a b", "blocked"),
    Case("alternative-proof", "other", 2, "True.intro"),
    Case("listed-constant", "truth", 3, "True.intro"),
    Case("unlisted-constant", "truth", 4, "True.intro", "allowlist"),
    Case("local-proof", "local", 4, "h"),
    Case("type-error", "truth", 1, "False.elim True.intro", "compile"),
    Case("incomplete-term", "truth", 2, "(", "parse"),
    Case("foreign-axiom", "untrusted", 1, "unverifiedFact", "axiom"),
    Case("after-error", "truth", 1, "by exact True.intro"),
    # These must stop before any Lean call, including the otherwise valid term.
    Case("stopped-at-cap", "truth", 1, "True.intro", "length", "length"),
    Case("over-limit", "truth", 1, BOUNDARY + " ", "format"),
    Case("empty", "truth", 1, "  ", "format"),
    Case("placeholder", "truth", 1, "by sorry", "format"),
    Case("inline-placeholder", "truth", 1, "`by admit`", "format"),
    Case("forbidden-comment", "truth", 1, "True.intro -- sorry", "format"),
    Case("extra-text", "truth", 1, "`True.intro` and more", "format"),
    Case("double-wrapper", "truth", 1, "``True.intro``", "format"),
    Case("assignment", "truth", 1, ":= True.intro", "format"),
    Case("declaration", "truth", 1, "theorem extra : True := True.intro", "format"),
    Case("native", "truth", 1, "by native_decide", "format"),
    Case("options", "truth", 1, "set_option maxHeartbeats 0 in True.intro", "format"),
)


def fixture(ds):
    require(
        ds.pin == PIN and sha(ds.grader.encode()) == ORIGIN,
        "control toolchain mismatch",
    )

    def task(namespace, goal, context="", blocked=()):
        return dict(
            namespace="Control" + namespace,
            statement="theorem probe " + goal,
            context=context,
            blocked=list(blocked),
        )

    comm = "(a b : Nat) : a + b = b + a"
    tasks = {
        "comm": task("Comm", comm, blocked=["Nat.add_comm"]),
        "alias": task(
            "Alias",
            comm,
            "theorem viaComm " + comm + " := Nat.add_comm a b",
            ["Nat.add_comm"],
        ),
        "truth": task("Truth", ": True"),
        "twice": task("Twice", "(P : Prop) (h : P) : P ∧ P"),
        "local": task("Local", "(P : Prop) (h : P) : P"),
        "other": task("Other", ": True", blocked=["Nat.add_comm"]),
        "untrusted": task("Untrusted", ": True", "axiom unverifiedFact : True"),
    }

    def allowed(t, level):
        return ["True.intro"] if level == 3 else []

    return SimpleNamespace(pin=ds.pin, grader=ds.grader, tasks=tasks, allowed=allowed)


def prepare(ds):
    active = []
    require(len({c.name for c in CASES}) == len(CASES), "duplicate control")
    for c in CASES:
        early, body = policy.prepare(c.response, c.finish)
        if c.expected in ("length", "format"):
            require(early == c.expected and not body, "precheck mismatch: " + c.name)
        else:
            require(early is None and body, "unexpected precheck: " + c.name)
            active.append(dict(c.row(), response=body))
    return policy.payload(fixture(ds), active)


def run(ds, verify):
    """Require correct preprocessing, payload construction and exact per-case verdicts."""
    expected_payload = prepare(ds)

    def checked(data):
        require(data == expected_payload, "control payload changed")
        return verify(data)

    observed = scoring.grade(fixture(ds), [c.row() for c in CASES], checked)
    differences = [
        f"{c.name} expected {c.expected}, got {reason}"
        for c, reason in zip(CASES, observed, strict=True)
        if c.expected != reason
    ]
    require(not differences, "control mismatch: " + " | ".join(differences))
    return dict(
        cases=len(CASES),
        lean_jobs=len(expected_payload["jobs"]),
        verdicts=dict(Counter(observed)),
    )
