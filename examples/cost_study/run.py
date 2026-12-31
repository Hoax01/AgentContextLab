"""Compare compact routed guidance with original and identical-control Codex runs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from examples.full_study.run import run_one

CASES = {"headers": "sdk", "elicitation": "sdk", "modern_http": "sdk",
         "cancellation": "openai", "tagged_union": "openai", "billing_probe": "openai"}
VARIANTS = ("baseline", "aa", "compact")
GUIDES = Path(__file__).resolve().parent / "guides"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def case_path(name, fixtures=None):
    if fixtures is not None:
        return fixtures / name
    wave = "full-v1" if name in ("headers", "elicitation", "cancellation", "tagged_union") else "full-wave2"
    return ROOT / "studies" / wave / name


def guide(name, variant, candidate=None, fixtures=None):
    if variant == "compact":
        return candidate or GUIDES / (CASES[name] + ".md")
    return case_path(name, fixtures) / "baseline.md"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--fixtures", type=Path, help="Directory containing additional pinned cases")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--candidate-guide", type=Path, help="Use one reviewed candidate guide for all selected cases")
    parser.add_argument("--timeout", type=int, default=1200)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--trust-repo", action="store_true")
    args = parser.parse_args()
    fixtures = args.fixtures.resolve() if args.fixtures else None
    if fixtures:
        if not args.candidate_guide:
            parser.error("Additional fixtures require a fixed --candidate-guide")
        available = sorted(p.name for p in fixtures.iterdir() if (p / "case.json").is_file())
    else:
        available = sorted(CASES)
    args.cases = args.cases or available
    if not args.cases or len(set(args.cases)) != len(args.cases) or not set(args.cases) <= set(available):
        parser.error("Unknown or duplicate case")
    if not args.trust_repo or args.trials < 2:
        parser.error("Pass --trust-repo and use at least two trials")
    out = args.output.resolve()
    candidate = args.candidate_guide.resolve() if args.candidate_guide else None
    if candidate and not candidate.is_file():
        parser.error("Candidate guide does not exist")
    out.mkdir(parents=True, exist_ok=args.resume)
    config = {"cases": sorted(args.cases), "trials": args.trials, "model": args.model,
              "guides": {n: {v: sha(guide(n, v, candidate, fixtures)) for v in VARIANTS} for n in args.cases}}
    config_path = out / "config.json"
    if config_path.exists():
        if not args.resume or json.loads(config_path.read_text(encoding="utf-8")) != config:
            raise SystemExit("Run configuration changed")
    else:
        config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    schedule = [(n, t, v) for n in args.cases for t in range(args.trials) for v in VARIANTS]
    random.Random(9417).shuffle(schedule)
    auth = Path.home() / ".codex/auth.json"
    if not auth.is_file():
        raise SystemExit("Codex file login required")
    with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as temp:
        home = Path(temp)
        shutil.copy2(auth, home / "auth.json")
        for name, trial, variant in schedule:
            dest = out / f"{name}-{trial}-{variant}"
            if (dest / "trace.json").is_file() and args.resume:
                continue
            if dest.exists():
                raise SystemExit("Inspect incomplete directory before retrying: " + str(dest))
            case = case_path(name, fixtures)
            row = run_one(case, variant, trial, dest, home, args.model, args.timeout,
                          instruction_path=guide(name, variant, candidate, fixtures), companion=case / "baseline.md")
            print(name, trial, variant, "finished=" + str(row["finished"]), "pass=" + str(row["pass"]), flush=True)


if __name__ == "__main__":
    main()
