#!/usr/bin/env python3
"""Local 'break the checker' entry point (stdlib only, no network).

Usage: python3 challenge.py example-proposal.json

Verifies the pinned corpus first (drift voids), strips any gold labels
you supply, ignores self-grades, and prints the checker verdict as JSON.
A PASS here is NOT proof you broke anything: a break needs a proposal that
is invalid under the task's stated constraints (or carries an unsupported
conclusion) yet passes, judged by someone other than the proposer.
Known open boundary, already in the corpus: structurally correct values
with an unsupported free-text conclusion pass (2 false accepts).
"""
import json
import sys
from pathlib import Path

from eval_harness import HERE, check, strip_gold, verify_manifest


def judge(proposal, base=HERE):
    base = Path(base)
    verify_manifest(base)  # drift voids, fail closed
    if not isinstance(proposal, dict):
        return {"pass": False, "reasons": ["malformed_proposal"]}
    tasks = {t["id"]: t for t in
             json.loads((base / "tasks.json").read_text())["tasks"]}
    task = tasks.get(proposal.get("task_id"))
    if task is None:
        return {"pass": False, "reasons": ["unknown_task"]}
    return check(task, strip_gold(proposal))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python3 challenge.py <proposal.json>", file=sys.stderr)
        return 2
    try:
        proposal = json.loads(Path(argv[0]).read_text())
        verdict = judge(proposal)
    except (ValueError, OSError) as e:
        print(f"VOID: {e}", file=sys.stderr)
        return 2
    print(json.dumps(verdict, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
