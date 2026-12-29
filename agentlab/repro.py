"""Reduce a bundled fixture while preserving a paired instruction regression."""
import argparse
import ast
import json
from pathlib import Path
from . import fixtures
from .experiment import trial_run, write_json


def subset_fixture(keep):
    names = set(keep)
    tree = ast.parse(fixtures.SOURCE)
    pieces = [ast.get_source_segment(fixtures.SOURCE, n) for n in tree.body if n.name in names]
    doc_lines = [line for line in fixtures.DOC.splitlines()
                 if not line or line.startswith("#") or line.split(":")[0] in names]
    return {
        "src/inventory.py": "\n\n".join(pieces) + "\n",
        "docs/rules.md": "\n".join(doc_lines) + "\n",
        "tests/public_cases.json": json.dumps({k: v for k, v in fixtures.PUBLIC.items() if k in names}, indent=2) + "\n",
    }


def shrink(items, oracle, budget):
    """Bounded delta debugging of removable items; oracle returns a Boolean."""
    kept, attempts, granularity = list(items), [], 2
    while kept and len(attempts) < budget:
        size = max(1, (len(kept) + granularity - 1) // granularity)
        reduced = False
        for start in range(0, len(kept), size):
            if len(attempts) >= budget:
                break
            candidate = kept[:start] + kept[start + size:]
            ok = bool(oracle(candidate))
            attempts.append({"kept": candidate, "reproduced": ok})
            if ok:
                kept, granularity, reduced = candidate, max(2, granularity - 1), True
                break
        if not reduced:
            if granularity >= len(kept):
                break
            granularity = min(len(kept), granularity * 2)
    return kept, attempts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Completed experiment report.json")
    parser.add_argument("--task", required=True)
    parser.add_argument("--trial", type=int, default=0)
    parser.add_argument("--budget", type=int, default=4, help="Maximum additional paired probes, after confirmation")
    args = parser.parse_args()
    report_path = Path(args.report).resolve()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report["status"] != "complete" or args.budget < 0:
        parser.error("A completed report and nonnegative budget are required")
    pair = next((p for p in report["summary"]["pairs"] if p["task"] == args.task and p["trial"] == args.trial), None)
    if not pair or pair["outcome"] != "regression":
        parser.error("Selected pair is not a regression")
    task = next(t for t in report["tasks"] if t["id"] == args.task)
    config = report["config"]
    out = report_path.parent / f"repro-{args.task}-{args.trial}"
    out.mkdir(exist_ok=False)
    seed = config["seed"] + args.trial
    counter = 0
    probes = []
    original = next(r for r in report["rows"] if r["task"] == args.task and
                    r["trial"] == args.trial and r["condition"] == "candidate")
    fields = ("public_ok", "hidden_ok", "docs_ok", "preserved", "check_ok")
    signature = lambda grade: tuple(grade.get(k) for k in fields)

    def oracle(files):
        nonlocal counter
        directory = out / f"probe-{counter}"
        directory.mkdir()
        results = {}
        for condition in ("baseline", "candidate"):
            results[condition] = trial_run(config["url"], directory / condition, task,
                                           report["instructions"][condition], seed, config["steps"],
                                           config["temperature"], config["context_mode"], files,
                                           config.get("instruction_mode", "system"), config.get("token_budget"))
        counter += 1
        b, c = results["baseline"], results["candidate"]
        ok = (b["grade"]["pass"] and b["stop"] == "finish" and not c["grade"]["pass"]
              and c["stop"] == original["stop"] and signature(c["grade"]) == signature(original["grade"]))
        probes.append({"probe": counter - 1, "reproduced": ok})
        write_json(out / "probes.json", probes)
        return ok

    # Confirm the original fixture before spending the reduction budget.
    if not oracle(None):
        print("Original regression did not reproduce. Evidence:", out)
        return
    target = task["function"]
    removable = [n for n in fixtures.PUBLIC if n != target]
    kept, attempts = shrink(removable, lambda names: oracle(subset_fixture([target, *names])), args.budget)
    files = subset_fixture([target, *kept])
    final = out / "fixture"
    final.mkdir()
    for name, content in files.items():
        path = final / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    write_json(out / "reduction.json", {"task": task["id"], "seed": seed, "kept": [target, *kept],
                                       "attempts": attempts, "note": "Single-seed tentative reduction."})
    print("Reduced fixture:", final)


if __name__ == "__main__":
    main()
