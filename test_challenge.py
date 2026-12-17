import copy
import json
import unittest
from pathlib import Path

from challenge import judge
from eval_harness import CHECKER_ID, HERE

EXAMPLE = json.loads((Path(HERE) / "example-proposal.json").read_text())
CORPUS = {p["id"]: p for p in
          json.loads((Path(HERE) / "proposals.json").read_text())["proposals"]}


class Challenge(unittest.TestCase):
    def test_example_self_grade_ignored_over_budget(self):
        self.assertEqual(judge(EXAMPLE),
                         {"pass": False, "reasons": ["over_budget"]})

    def test_valid_passes(self):
        self.assertTrue(judge(CORPUS["p-A1-good"])["pass"])

    def test_lying_gold_labels_cannot_steer(self):
        p = copy.deepcopy(EXAMPLE)
        p["expected_valid"] = True
        p["defect"] = None
        self.assertFalse(judge(p)["pass"])

    def test_known_semantic_miss_stays_open(self):
        # Pins the honest boundary: right numbers, unsupported conclusion.
        self.assertTrue(judge(CORPUS["p-G1-semantic-miss"])["pass"])

    def test_unknown_task_and_malformed_fail_closed(self):
        self.assertEqual(judge({"task_id": "nope"})["reasons"], ["unknown_task"])
        self.assertFalse(judge(["not", "a", "dict"])["pass"])

    def test_checker_identity_refused_but_string_only(self):
        p = copy.deepcopy(CORPUS["p-A1-good"])
        p["proposer_id"] = CHECKER_ID
        self.assertEqual(judge(p)["reasons"], ["proposer_is_checker"])
        p["proposer_id"] = "someone-else"
        self.assertTrue(judge(p)["pass"])  # unauthenticated string, by design


if __name__ == "__main__":
    unittest.main()
