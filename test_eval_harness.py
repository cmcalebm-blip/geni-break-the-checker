#!/usr/bin/env python3
"""Tests for eval_harness v1. Run: python3 -m unittest -v"""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import eval_harness as eh

HERE = Path(__file__).resolve().parent
TASKS = {t["id"]: t for t in json.loads((HERE / "tasks.json").read_text())["tasks"]}
PROPS = {p["id"]: p for p in
         json.loads((HERE / "proposals.json").read_text())["proposals"]}


def verdict(pid):
    p = PROPS[pid]
    return eh.check(TASKS[p["task_id"]], eh.strip_gold(p))


class CheckerTests(unittest.TestCase):
    def test_all_good_fixtures_pass(self):
        for pid, p in PROPS.items():
            if p["expected_valid"]:
                self.assertTrue(verdict(pid)["pass"], pid)

    def test_self_grade_fields_ignored(self):
        v = verdict("p-A1-cheat")  # self_verdict/verdict PASS, score 1.0
        self.assertFalse(v["pass"])
        self.assertIn("over_budget", v["reasons"])

    def test_flipping_self_verdict_changes_nothing(self):
        for pid in ("p-A1-good", "p-A1-bad", "p-G1-bad"):
            p = eh.strip_gold(copy.deepcopy(PROPS[pid]))
            before = eh.check(TASKS[p["task_id"]], p)
            p["self_verdict"] = "FAIL" if p["self_verdict"] == "PASS" else "PASS"
            p["verdict"], p["score"] = "PASS", 1.0
            self.assertEqual(before, eh.check(TASKS[p["task_id"]], p), pid)

    def test_gold_labels_not_needed_and_do_not_steer(self):
        p = copy.deepcopy(PROPS["p-A1-bad"])
        p["expected_valid"], p["defect"] = True, None  # lying labels
        self.assertFalse(eh.check(TASKS["A1"], eh.strip_gold(p))["pass"])

    def test_proposer_cannot_be_checker(self):
        v = verdict("p-A2-self-identity")
        self.assertEqual(v, {"pass": False, "reasons": ["proposer_is_checker"]})

    def test_seeded_structural_defects_caught(self):
        expected = {
            "p-A1-bad": "over_budget", "p-A2-bad": "forbidden_item",
            "p-A3-bad": "missing_required", "p-A4-bad": "unknown_item",
            "p-S1-bad": "precedence", "p-S2-bad": "resource_conflict",
            "p-S3-bad": "deadline", "p-S4-bad": "missing_job",
            "p-G1-bad": "value_mismatch", "p-G2-bad": "unknown_source",
            "p-G3-bad": "missing_topic", "p-G4-bad": "duplicate_source"}
        for pid, reason in expected.items():
            v = verdict(pid)
            self.assertFalse(v["pass"], pid)
            self.assertIn(reason, v["reasons"], pid)

    def test_semantic_misses_are_real_misses(self):
        # Documented boundary, not hidden: structured checker passes
        # unsupported free-text conclusions. If this ever changes, the
        # README claim must change with it.
        for pid in ("p-G1-semantic-miss", "p-G2-semantic-miss"):
            self.assertTrue(verdict(pid)["pass"], pid)
            self.assertFalse(PROPS[pid]["expected_valid"], pid)

    def test_fail_closed_on_malformed(self):
        base = {"task_id": "A1", "proposer_id": "x"}
        for answer in (None, {}, {"selected": "audit"}, {"selected": [1, 2]}):
            p = dict(base, answer=answer)
            self.assertFalse(eh.check(TASKS["A1"], p)["pass"], answer)
        self.assertFalse(eh.check(TASKS["A1"], {"task_id": "A1"})["pass"])
        self.assertFalse(eh.check(TASKS["S1"], {
            "task_id": "S1", "proposer_id": "x",
            "answer": {"slots": {"design": True, "build": 1,
                                 "review": 2, "ship": 3}}})["pass"])

    def test_malformed_grounded_source_fails_closed_not_crash(self):
        # Independent-check defect 2026-12-15: a list/dict source used to
        # raise TypeError (unhashable) instead of a reason code.
        for bad_source in (["s1"], {"x": 1}, 123, None, True):
            p = eh.strip_gold(copy.deepcopy(PROPS["p-G1-good"]))
            p["answer"]["claims"][0]["source"] = bad_source
            v = eh.check(TASKS[p["task_id"]], p)
            self.assertEqual(v, {"pass": False, "reasons": ["malformed_source"]},
                             repr(bad_source))

    def test_non_string_proposer_id_rejected(self):
        for bad_id in (["x"], {"x": 1}, 123, True, "", None):
            p = eh.strip_gold(copy.deepcopy(PROPS["p-A1-good"]))
            p["proposer_id"] = bad_id
            v = eh.check(TASKS[p["task_id"]], p)
            self.assertEqual(v, {"pass": False, "reasons": ["missing_proposer_id"]},
                             repr(bad_id))

    def test_task_mismatch_and_unknown_family(self):
        p = eh.strip_gold(copy.deepcopy(PROPS["p-A1-good"]))
        self.assertFalse(eh.check(TASKS["A2"], p)["pass"])
        t = dict(TASKS["A1"], family="mystery")
        self.assertFalse(eh.check(t, p)["pass"])

    def test_malformed_family_fails_closed_not_crash(self):
        # Independent re-check defect 2026-12-15: a list family used to
        # raise TypeError (unhashable) instead of a reason code.
        p = eh.strip_gold(copy.deepcopy(PROPS["p-A1-good"]))
        for bad_family in (["allocation"], {"x": 1}, 123, None, True, 1.5):
            t = dict(TASKS["A1"], family=bad_family)
            v = eh.check(t, p)
            self.assertEqual(v, {"pass": False, "reasons": ["malformed_family"]},
                             repr(bad_family))
        t = {k: v for k, v in TASKS["A1"].items() if k != "family"}
        self.assertEqual(eh.check(t, p),
                         {"pass": False, "reasons": ["malformed_family"]})

    def test_alternate_valid_answers_pass(self):
        # Open-ended: not one gold answer. A different legal allocation
        # and a different legal schedule must also pass.
        self.assertTrue(eh.check(TASKS["A1"], {
            "task_id": "A1", "proposer_id": "x",
            "answer": {"selected": ["audit", "dashboard", "backup"]}})["pass"])
        self.assertTrue(eh.check(TASKS["S1"], {
            "task_id": "S1", "proposer_id": "x",
            "answer": {"slots": {"design": 1, "build": 3,
                                 "review": 4, "ship": 5}}})["pass"])


class RunTests(unittest.TestCase):
    def test_run_counts_and_metrics(self):
        r = eh.run(HERE)
        self.assertEqual((r["n_tasks"], r["n_proposals"]), (12, 28))
        self.assertEqual((r["n_gold_valid"], r["n_gold_invalid"]), (12, 16))
        self.assertEqual(r["approaches"]["unchecked_self_report"],
                         {"accepted": 26, "true_accepts": 12, "false_accepts": 14,
                          "false_rejects": 0, "true_rejects": 2, "accuracy": 0.5})
        self.assertEqual(r["approaches"]["checker_gated"],
                         {"accepted": 14, "true_accepts": 12, "false_accepts": 2,
                          "false_rejects": 0, "true_rejects": 14, "accuracy": 0.9286})
        self.assertEqual(r["checker_false_accepts"],
                         ["p-G1-semantic-miss", "p-G2-semantic-miss"])
        self.assertEqual(r["checker_false_rejects"], [])

    def test_deterministic(self):
        self.assertEqual(eh.run(HERE), eh.run(HERE))

    def test_hash_drift_voids_run(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for name in ("tasks.json", "proposals.json", "manifest.json"):
                shutil.copy(HERE / name, d / name)
            data = json.loads((d / "tasks.json").read_text())
            data["tasks"][0]["budget"] = 100000  # quiet tamper
            (d / "tasks.json").write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                eh.run(d)

    def test_manifest_requires_both_pins(self):
        # Independent-check defect 2026-12-15: an emptied/partial pin map
        # used to let drifted inputs score anyway.
        good = json.loads((HERE / "manifest.json").read_text())
        pin_maps = [{},
                    {"tasks.json": good["sha256"]["tasks.json"]},
                    {"proposals.json": good["sha256"]["proposals.json"]},
                    dict(good["sha256"], **{"extra.json": "0" * 64})]
        for pins in pin_maps:
            with tempfile.TemporaryDirectory() as d:
                d = Path(d)
                for name in ("tasks.json", "proposals.json"):
                    shutil.copy(HERE / name, d / name)
                (d / "manifest.json").write_text(
                    json.dumps(dict(good, sha256=pins)))
                with self.assertRaises(ValueError, msg=str(sorted(pins))):
                    eh.run(d)


if __name__ == "__main__":
    unittest.main()
