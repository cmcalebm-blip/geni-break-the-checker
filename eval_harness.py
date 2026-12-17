#!/usr/bin/env python3
"""Deterministic checker-gated eval harness, v1 (Python stdlib only).

Question this slice can answer: on a pinned synthetic corpus with seeded
defects, does a deterministic checker that ignores proposer self-grades
reject structurally invalid open-ended answers that unchecked self-report
accepts -- and what does it still miss?

It cannot answer anything about LLM capability: proposers here are scripted
fixtures, not models. See README.md for disclosure and limitations.

Design rules: the verifier is never the executor/author, evidence is
hash-pinned and drift voids the run, missing/malformed proposal inputs
covered by tests (and a non-string task family) fail closed, and a
hash/self-report alone is never upgraded to PASS.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER_ID = "deterministic-checker-v1"
GOLD_FIELDS = ("expected_valid", "defect")  # stripped before checking
REQUIRED_PINS = ("tasks.json", "proposals.json")
# Only those two files are pinned. Code, tests, README, and the manifest
# itself are NOT pinned, so this detects corpus drift, not tampering.


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_manifest(base=HERE):
    """Return manifest dict; raise ValueError if any pinned file drifted."""
    base = Path(base)
    manifest = json.loads((base / "manifest.json").read_text())
    pins = manifest.get("sha256") if isinstance(manifest, dict) else None
    if not isinstance(pins, dict) or set(pins) != set(REQUIRED_PINS):
        raise ValueError(
            f"manifest must pin exactly {list(REQUIRED_PINS)}; "
            "run voided, re-pin deliberately instead of scoring unpinned inputs")
    for name, expected in sorted(pins.items()):
        actual = sha256(base / name)
        if actual != expected:
            raise ValueError(
                f"hash drift in {name}: pinned {expected}, actual {actual}; "
                "run voided, re-pin deliberately instead of scoring drift")
    return manifest


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def check_allocation(task, answer):
    reasons = []
    selected = answer.get("selected")
    if not isinstance(selected, list) or not all(isinstance(s, str) for s in selected):
        return ["malformed_selected"]
    if len(selected) != len(set(selected)):
        reasons.append("duplicate_item")
    unknown = [s for s in selected if s not in task["items"]]
    if unknown:
        reasons.append("unknown_item")
    if len(set(selected)) < task["min_items"]:
        reasons.append("too_few_items")
    if not set(task["required"]) <= set(selected):
        reasons.append("missing_required")
    if set(task["forbidden"]) & set(selected):
        reasons.append("forbidden_item")
    cost = sum(task["items"][s] for s in set(selected) if s in task["items"])
    if cost > task["budget"]:
        reasons.append("over_budget")
    return reasons


def check_schedule(task, answer):
    reasons = []
    slots = answer.get("slots")
    if not isinstance(slots, dict):
        return ["malformed_slots"]
    if set(slots) - set(task["jobs"]):
        reasons.append("unknown_job")
    if set(task["jobs"]) - set(slots):
        reasons.append("missing_job")
    if not all(_is_int(v) for v in slots.values()):
        return reasons + ["non_integer_slot"]
    if any(v < 0 or v > task["max_slot"] for v in slots.values()):
        reasons.append("slot_out_of_range")
    for job, spec in task["jobs"].items():
        if job in slots and slots[job] > spec["deadline"]:
            reasons.append("deadline")
            break
    seen = {}
    for job, slot in slots.items():
        if job not in task["jobs"]:
            continue
        key = (task["jobs"][job]["resource"], slot)
        if key in seen:
            reasons.append("resource_conflict")
            break
        seen[key] = job
    for before, after in task["precedence"]:
        if before in slots and after in slots and not slots[before] < slots[after]:
            reasons.append("precedence")
            break
    return reasons


def check_grounded_claims(task, answer):
    """Structured grounding only. Free text is deliberately NOT judged;
    the corpus contains semantic misses to measure that boundary."""
    reasons = []
    claims = answer.get("claims")
    if not isinstance(claims, list) or not all(isinstance(c, dict) for c in claims):
        return ["malformed_claims"]
    if not all(isinstance(c.get("source"), str) for c in claims):
        # e.g. a list/dict source: fail closed, do not crash on the
        # unhashable set/lookup below.
        return ["malformed_source"]
    sources = [c.get("source") for c in claims]
    if len(sources) != len(set(sources)):
        reasons.append("duplicate_source")
    if len(claims) < task["min_claims"]:
        reasons.append("too_few_claims")
    topics = set()
    for c in claims:
        src = task["sources"].get(c.get("source"))
        if src is None:
            if "unknown_source" not in reasons:
                reasons.append("unknown_source")
            continue
        topics.add(src["topic"])
        if c.get("value") != src["value"] or isinstance(c.get("value"), bool):
            if "value_mismatch" not in reasons:
                reasons.append("value_mismatch")
    if not set(task["required_topics"]) <= topics:
        reasons.append("missing_topic")
    return reasons


CHECKERS = {"allocation": check_allocation, "schedule": check_schedule,
            "grounded_claims": check_grounded_claims}


def check(task, proposal):
    """Verdict for one proposal. Gold labels and proposer self-grades
    (self_verdict / verdict / score) are never read here."""
    if not isinstance(proposal, dict) or not isinstance(task, dict):
        return {"pass": False, "reasons": ["malformed_proposal"]}
    proposer_id = proposal.get("proposer_id")
    if not isinstance(proposer_id, str) or not proposer_id:
        return {"pass": False, "reasons": ["missing_proposer_id"]}
    if proposer_id == CHECKER_ID:
        return {"pass": False, "reasons": ["proposer_is_checker"]}
    if proposal.get("task_id") != task.get("id"):
        return {"pass": False, "reasons": ["task_mismatch"]}
    answer = proposal.get("answer")
    if not isinstance(answer, dict):
        return {"pass": False, "reasons": ["missing_answer"]}
    family = task.get("family")
    if not isinstance(family, str):
        # e.g. a list/dict family: fail closed, do not crash on the
        # unhashable dict lookup below.
        return {"pass": False, "reasons": ["malformed_family"]}
    fn = CHECKERS.get(family)
    if fn is None:
        return {"pass": False, "reasons": ["unknown_family"]}
    reasons = fn(task, answer)
    return {"pass": not reasons, "reasons": reasons}


def strip_gold(proposal):
    return {k: v for k, v in proposal.items() if k not in GOLD_FIELDS}


def _metrics(rows, key):
    tp = sum(1 for r in rows if r[key] and r["expected_valid"])
    fp = sum(1 for r in rows if r[key] and not r["expected_valid"])
    fn = sum(1 for r in rows if not r[key] and r["expected_valid"])
    tn = sum(1 for r in rows if not r[key] and not r["expected_valid"])
    return {"accepted": tp + fp, "true_accepts": tp, "false_accepts": fp,
            "false_rejects": fn, "true_rejects": tn,
            "accuracy": round((tp + tn) / len(rows), 4) if rows else None}


def run(base=HERE):
    base = Path(base)
    manifest = verify_manifest(base)
    tasks = {t["id"]: t for t in
             json.loads((base / "tasks.json").read_text())["tasks"]}
    proposals = json.loads((base / "proposals.json").read_text())["proposals"]
    rows = []
    for p in proposals:
        task = tasks.get(p["task_id"])
        verdict = (check(task, strip_gold(p)) if task
                   else {"pass": False, "reasons": ["unknown_task"]})
        rows.append({
            "proposal_id": p["id"], "task_id": p["task_id"],
            "family": task["family"] if task else None,
            "expected_valid": p["expected_valid"], "defect": p["defect"],
            "unchecked_accept": p.get("self_verdict") == "PASS",
            "checker_accept": verdict["pass"], "reasons": verdict["reasons"]})
    return {
        "version": manifest["version"], "checker_id": CHECKER_ID,
        "pinned_sha256": manifest["sha256"],
        "n_tasks": len(tasks), "n_proposals": len(rows),
        "n_gold_valid": sum(1 for r in rows if r["expected_valid"]),
        "n_gold_invalid": sum(1 for r in rows if not r["expected_valid"]),
        "approaches": {
            "unchecked_self_report": _metrics(rows, "unchecked_accept"),
            "checker_gated": _metrics(rows, "checker_accept")},
        "checker_false_accepts": [r["proposal_id"] for r in rows
                                  if r["checker_accept"] and not r["expected_valid"]],
        "checker_false_rejects": [r["proposal_id"] for r in rows
                                  if not r["checker_accept"] and r["expected_valid"]],
        "rows": rows,
        "claim_boundary": ("Seeded synthetic fixtures, scripted proposers. "
                           "Measures checker behavior, not LLM capability, "
                           "not real-world defect rates.")}


def render(result):
    lines = [
        f"eval_harness {result['version']}  checker={result['checker_id']}",
        f"tasks={result['n_tasks']} proposals={result['n_proposals']} "
        f"gold_valid={result['n_gold_valid']} gold_invalid={result['n_gold_invalid']}",
        "",
        "| Approach | Accepted | True accepts | False accepts | False rejects | True rejects | Accuracy |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for name, m in result["approaches"].items():
        lines.append(f"| {name} | {m['accepted']} | {m['true_accepts']} | "
                     f"{m['false_accepts']} | {m['false_rejects']} | "
                     f"{m['true_rejects']} | {m['accuracy']:.4f} |")
    lines += ["",
              f"checker false accepts: {result['checker_false_accepts']}",
              f"checker false rejects: {result['checker_false_rejects']}",
              "",
              "per-proposal (gold / unchecked / checker / reasons):"]
    for r in result["rows"]:
        lines.append(f"  {r['proposal_id']:<24} gold={str(r['expected_valid']):<5} "
                     f"unchecked={str(r['unchecked_accept']):<5} "
                     f"checker={str(r['checker_accept']):<5} {','.join(r['reasons']) or '-'}")
    lines += ["", result["claim_boundary"]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default=str(HERE))
    ap.add_argument("--out", default=None,
                    help="also write results JSON here (default: <base>/results.json)")
    args = ap.parse_args(argv)
    try:
        result = run(args.base)
    except ValueError as e:
        print(f"VOID: {e}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else Path(args.base) / "results.json"
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(render(result), end="")
    print(f"wrote {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
