"""Task-clustered descriptive summaries for paired experiments."""
from collections import defaultdict
from statistics import mean
import random


def paired_effect(rows, draws=5000, seed=2026):
    pairs = defaultdict(dict)
    for row in rows:
        pairs[row["task"], row["trial"]][row["condition"]] = row
    by_task = defaultdict(list)
    excluded = 0
    for (task, _), pair in pairs.items():
        if set(pair) != {"baseline", "candidate"} or any(r.get("stop") == "model_error" for r in pair.values()):
            excluded += 1
            continue
        by_task[task].append(int(pair["candidate"]["pass"]) - int(pair["baseline"]["pass"]))
    task_means = {task: mean(values) for task, values in sorted(by_task.items())}
    values = list(task_means.values())
    interval = None
    if len(values) >= 2 and draws > 0:
        rng = random.Random(seed)
        samples = sorted(mean(rng.choices(values, k=len(values))) for _ in range(draws))
        interval = [samples[int(0.025 * (draws - 1))], samples[int(0.975 * (draws - 1))]]
    return {
        "task_count": len(values), "paired_runs": sum(map(len, by_task.values())),
        "excluded_incomplete_or_model_error": excluded,
        "candidate_minus_baseline_by_task": task_means,
        "equal_task_weighted_difference": mean(values) if values else None,
        "exploratory_task_bootstrap_95_percentile": interval,
        "caution": "Tasks may be correlated. Small samples make this interval unstable.",
    }
