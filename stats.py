"""Analyse pairwise judgments: is the candidate model really better, and can we trust the judge?

Reports
- Win / loss / tie counts for the candidate vs the baseline.
- Win rate (ties excluded) with a 95% Wilson confidence interval.
- Two-sided exact sign test: could this result be chance?
- Net preference with a 95% bootstrap confidence interval.
- The same numbers per language, with a warning when samples are too small.
- Judge reliability: position consistency, and agreement with human reviewers
  (raw agreement and Cohen's kappa).

Usage
    python stats.py results/judgments.jsonl
    python stats.py sample_judgments.jsonl   # illustrative data shipped with the repo

Standard library only.
"""

import json
import math
import random
import sys
from collections import Counter, defaultdict

Z95 = 1.959964


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def wilson_interval(successes, n, z=Z95):
    """95% confidence interval for a proportion. Behaves well for small n, unlike p +/- 2*SE."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def sign_test_p(wins, losses):
    """Two-sided exact binomial (sign) test, ties excluded. H0: wins and losses equally likely."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def bootstrap_net_preference(verdicts, iterations=5000, seed=7):
    """95% bootstrap CI for (wins - losses) / total, resampling items with replacement."""
    score = {"candidate": 1, "baseline": -1, "tie": 0}
    values = [score[v] for v in verdicts]
    if not values:
        return (0.0, 0.0, 0.0)
    rng = random.Random(seed)
    n = len(values)
    stats = sorted(sum(rng.choice(values) for _ in range(n)) / n for _ in range(iterations))
    return (sum(values) / n, stats[int(0.025 * iterations)], stats[int(0.975 * iterations) - 1])


def cohen_kappa(pairs):
    """Agreement between judge and humans, corrected for agreement expected by chance."""
    n = len(pairs)
    if n == 0:
        return float("nan")
    observed = sum(a == b for a, b in pairs) / n
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[c] * right[c] for c in set(left) | set(right)) / (n * n)
    if expected == 1:
        return 1.0
    return (observed - expected) / (1 - expected)


def summarise(rows, label):
    counts = Counter(r["verdict"] for r in rows)
    wins, losses, ties = counts["candidate"], counts["baseline"], counts["tie"]
    decided = wins + losses
    lo, hi = wilson_interval(wins, decided)
    p = sign_test_p(wins, losses)
    net, net_lo, net_hi = bootstrap_net_preference([r["verdict"] for r in rows])
    rate = f"{wins / decided:.0%}" if decided else "n/a"
    print(f"{label:<10} n={len(rows):<3} wins={wins:<3} losses={losses:<3} ties={ties:<3} "
          f"win rate={rate} (95% CI {lo:.0%}-{hi:.0%})  sign test p={p:.3f}  "
          f"net pref={net:+.2f} (95% CI {net_lo:+.2f} to {net_hi:+.2f})")
    if decided < 20:
        print(f"{'':<10} caution: only {decided} decided comparisons, too few for a firm conclusion")
    return p


def main(path):
    rows = load_jsonl(path)
    print(f"Pairwise evaluation: candidate vs baseline ({len(rows)} prompts)\n")

    print("Overall")
    p = summarise(rows, "all")
    verdict = ("candidate is significantly better" if p < 0.05 and
               sum(r["verdict"] == "candidate" for r in rows) > sum(r["verdict"] == "baseline" for r in rows)
               else "baseline is significantly better" if p < 0.05
               else "no significant difference")
    print(f"\nConclusion at the 5% level: {verdict}.\n")

    print("By language")
    by_lang = defaultdict(list)
    for r in rows:
        by_lang[r["language"]].append(r)
    for lang in sorted(by_lang):
        summarise(by_lang[lang], lang)

    print("\nJudge reliability")
    consistent = sum(
        {"A": "baseline", "B": "candidate"}.get(r["judge_first"], "tie") ==
        {"A": "candidate", "B": "baseline"}.get(r["judge_swapped"], "tie")
        for r in rows)
    print(f"Position consistency: {consistent}/{len(rows)} ({consistent / len(rows):.0%}) "
          "gave the same verdict when the answer order was swapped")

    reviewed = [(r["verdict"], r["human_verdict"]) for r in rows if r.get("human_verdict")]
    if reviewed:
        agree = sum(a == b for a, b in reviewed)
        print(f"Judge vs human: {agree}/{len(reviewed)} agree ({agree / len(reviewed):.0%}), "
              f"Cohen's kappa = {cohen_kappa(reviewed):.2f}")
        disagreements = [r["id"] for r in rows if r.get("human_verdict") and r["human_verdict"] != r["verdict"]]
        if disagreements:
            print(f"Read these by hand before trusting the judge: {', '.join(disagreements)}")
    else:
        print("No human verdicts yet: fill in human_verdict for the flagged rows.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sample_judgments.jsonl")
