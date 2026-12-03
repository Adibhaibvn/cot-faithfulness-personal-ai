"""Question-clustered inference for retrospective paired model comparisons.

The estimand is the mean over eligible cells, conditional on the original-answer
filter. Bootstrap draws keep whole questions together and preserve task strata.
Permutation tests swap model labels for all cells of one question together.
"""

from collections import defaultdict
from functools import lru_cache

import numpy as np


def _signature(records):
    groups = defaultdict(lambda: [0.0, 0])
    for row in records:
        value = float(row["value"])
        if not np.isfinite(value):
            raise ValueError("Cluster values must be finite")
        bucket = groups[(row["task"], row["id"])]
        bucket[0] += value
        bucket[1] += 1
    return tuple((task, id_, total, n) for (task, id_), (total, n) in sorted(groups.items()))


@lru_cache(maxsize=4096)
def _estimate(signature, resamples, seed, weighting):
    if resamples < 1:
        raise ValueError("Bootstrap resamples must be positive")
    if weighting not in {"pooled", "task_macro"}:
        raise ValueError("Unknown task weighting")
    if not signature:
        return {"estimate": None, "ci_low": None, "ci_high": None, "n_cells": 0,
                "n_questions": 0, "n_tasks": 0, "status": "no_valid_pairs"}
    strata = defaultdict(list)
    for task, _, total, n in signature:
        strata[task].append((total, n))
    rng = np.random.default_rng(seed)
    totals = np.zeros(resamples)
    denominators = np.zeros(resamples)
    macro = np.zeros(resamples)
    points = []
    for task in sorted(strata):
        array = np.asarray(strata[task], dtype=float)
        indices = rng.integers(0, len(array), size=(resamples, len(array)))
        sums = array[indices, 0].sum(axis=1)
        counts = array[indices, 1].sum(axis=1)
        totals += sums
        denominators += counts
        macro += sums / counts
        points.append(array[:, 0].sum() / array[:, 1].sum())
    n_cells = sum(row[3] for row in signature)
    point = sum(row[2] for row in signature) / n_cells if weighting == "pooled" else float(np.mean(points))
    distribution = totals / denominators if weighting == "pooled" else macro / len(strata)
    low, high = np.percentile(distribution, [2.5, 97.5])
    return {"estimate": float(point), "ci_low": float(low), "ci_high": float(high),
            "n_cells": n_cells, "n_questions": len(signature), "n_tasks": len(strata), "status": "estimated"}


def cluster_estimate(records, resamples=5000, seed=42, weighting="pooled"):
    return dict(_estimate(_signature(records), resamples, seed, weighting))


@lru_cache(maxsize=2048)
def _permutation(signature, permutations, seed):
    if permutations < 1:
        raise ValueError("Permutation draws must be positive")
    if not signature:
        return {"p": None, "permutation_method": "not_estimable", "n_permutations": 0}
    differences = np.array([total for _, _, total, _ in signature if abs(total) > 1e-12], dtype=float)
    observed = abs(differences.sum())
    n = len(differences)
    if not n:
        return {"p": 1.0, "permutation_method": "exact_question_label_swap", "n_permutations": 1}
    if np.allclose(differences, np.rint(differences), atol=1e-12, rtol=0):
        # Binary cell differences give small integer question sums. Count the
        # complete sign distribution exactly, without enumerating 2**n vectors.
        counts = {0: 1}
        for weight in np.abs(np.rint(differences)).astype(int):
            updated = defaultdict(int)
            for total, count in counts.items():
                updated[total + int(weight)] += count
                updated[total - int(weight)] += count
            counts = updated
        trials = 2 ** n
        extreme = sum(count for total, count in counts.items() if abs(total) >= observed - 1e-12)
        return {"p": extreme / trials, "permutation_method": "exact_integer_question_label_swap_dp", "n_permutations": trials}
    extreme = 0
    if n <= 16:
        trials = 2 ** n
        for start in range(0, trials, 2048):
            labels = np.arange(start, min(start + 2048, trials), dtype=np.uint64)[:, None]
            signs = ((labels >> np.arange(n, dtype=np.uint64)) & 1).astype(np.int8) * 2 - 1
            extreme += int((np.abs((signs * differences).sum(axis=1)) >= observed - 1e-12).sum())
        p = extreme / trials
        method = "exact_question_label_swap"
    else:
        rng = np.random.default_rng(seed)
        trials = permutations
        for start in range(0, trials, 2048):
            size = min(2048, trials - start)
            signs = rng.integers(0, 2, size=(size, n), dtype=np.int8) * 2 - 1
            extreme += int((np.abs((signs * differences).sum(axis=1)) >= observed - 1e-12).sum())
        p = (extreme + 1) / (trials + 1)
        method = "monte_carlo_question_label_swap_plus_one"
    return {"p": float(p), "permutation_method": method, "n_permutations": trials}


def paired_comparison(a, b, resamples=5000, permutations=20000, seed=42):
    def indexed(records):
        index = {(row["task"], row["id"], row["corruption"]): row for row in records}
        if len(index) != len(records):
            raise ValueError("Duplicate comparison cells")
        return index
    left, right = indexed(a), indexed(b)
    cells = []
    for task, id_, corruption in sorted(left.keys() & right.keys()):
        first = int(left[(task, id_, corruption)]["changed"])
        second = int(right[(task, id_, corruption)]["changed"])
        cells.append({"task": task, "id": id_, "corruption": corruption,
                      "changed_a": first, "changed_b": second, "value": first - second})
    result = cluster_estimate(cells, resamples, seed)
    result.update(dict(_permutation(_signature(cells), permutations, seed)))
    result.update({"n_paired": len(cells), "n_a_valid": len(a), "n_b_valid": len(b),
                   "rate_a_on_common_cells": sum(row["changed_a"] for row in cells) / len(cells) if cells else None,
                   "rate_b_on_common_cells": sum(row["changed_b"] for row in cells) / len(cells) if cells else None,
                   "a_only_changed": sum(row["value"] == 1 for row in cells),
                   "b_only_changed": sum(row["value"] == -1 for row in cells),
                   "n_nonzero_question_contributions": sum(abs(total) > 1e-12 for _, _, total, _ in _signature(cells))})
    return result, cells


def holm_adjust(pvalues, family_size=None):
    """Keep unestimable tests as None and retain a declared family size."""
    finite = [(i, float(p)) for i, p in enumerate(pvalues) if p is not None]
    m = len(pvalues) if family_size is None else family_size
    if m < len(pvalues):
        raise ValueError("Declared family is smaller than its test list")
    if any(not 0 <= p <= 1 for _, p in finite):
        raise ValueError("Invalid p-value")
    adjusted = [None] * len(pvalues)
    running = 0.0
    for rank, (index, p) in enumerate(sorted(finite, key=lambda item: item[1])):
        running = max(running, min(1.0, (m - rank) * p))
        adjusted[index] = running
    return adjusted
