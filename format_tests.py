"""Run offline against the installed 1.1.0 wheel with Python's unittest."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from leanadapt import policy, scoring


class FormattingTests(unittest.TestCase):
    def test_equivalent_terms(self):
        for text in ["by rfl", "`by rfl`", " \n` by rfl ` ", "```lean4\nby rfl\n```"]:
            self.assertEqual(policy.prepare(text, "stop"), (None, "by rfl"))
        self.assertEqual(
            policy.prepare("`by\n  exact h`", "stop"), (None, "by\n  exact h")
        )

    def test_rejects_embedded_duplicate_disallowed_and_oversize(self):
        for text in [
            "``",
            "`  `",
            "`by rfl",
            "proof `rfl`",
            "`rfl`\nextra",
            "`rfl` `rfl`",
            "``rfl``",
            "`by sorry`",
            "`:= rfl`",
            "`by native_decide`",
            "`#eval 1`",
            "```lean\n`rfl`\n```",
        ]:
            self.assertEqual(policy.prepare(text, "stop"), ("format", ""))
        limit = "`" + "α" * 16383 + "`"
        self.assertIsNone(policy.prepare(limit, "stop")[0])
        self.assertEqual(policy.prepare(limit + " ", "stop")[0], "format")
        self.assertEqual(policy.prepare("`rfl`", "length")[0], "length")
        self.assertEqual(policy.prepare("`rfl`", "error")[0], "format")

    def test_any_model_same_job_and_raw_hash(self):
        ds = SimpleNamespace(
            pin="mock",
            grader="import Lean",
            tasks={
                "x": {
                    "namespace": "Test",
                    "context": "",
                    "statement": "theorem x : True",
                    "blocked": [],
                }
            },
        )
        for model in ("glm", "gpt", "nano", "deep", "ink", "unseen"):
            row = dict(
                task="x",
                level="L1",
                attempt=1,
                sha256="a" * 64,
                model=model,
                response="`by rfl`",
                finish="stop",
            )

            def verify(payload):
                self.assertEqual(payload["jobs"][0]["body"], "by rfl")
                return "RESULT 0 compile"

            self.assertEqual(scoring.grade(ds, [row], verify), ["compile"])
            self.assertNotEqual(
                scoring.score(row, "compile")["prediction_sha256"],
                scoring.score(dict(row, response="by rfl"), "compile")[
                    "prediction_sha256"
                ],
            )

    def test_scores_are_versioned(self):
        ds = SimpleNamespace(sample={"x": {"L1_sha256": "a" * 64}}, keys=[("x", "L1")])
        row = dict(
            task="x",
            level="L1",
            attempt=1,
            sha256="a" * 64,
            model="unseen",
            response="`rfl`",
            finish="stop",
        )
        scored = scoring.score(row, "compile")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scores.jsonl"
            path.write_text(json.dumps(scored) + "\n")
            self.assertEqual(scoring.read(path, ds, True)[("x", "L1")], scored)
            self.assertEqual(scored.pop("format_policy"), "single-backtick-v1")
            for old in [scored, dict(scored, format_policy="legacy")]:
                path.write_text(json.dumps(old) + "\n")
                with self.assertRaises(ValueError):
                    scoring.read(path, ds, True)
                with self.assertRaises(ValueError):
                    scoring.evaluate(ds, {("x", "L1"): row}, path, True, 1, self.fail)


if __name__ == "__main__":
    unittest.main()
