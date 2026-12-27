# Multilingual LLM evaluation: is the new model really better?

A small, end-to-end pairwise evaluation for deciding whether a **candidate model** should
replace a **baseline model**. It mirrors the release-gate evaluations I ran for a
multilingual AI support assistant: automated judging, a human check on the judge,
and statistics that say how much the result can be trusted.

The focus is not the leaderboard number. It is whether the number means what we think it means.

## What it does

| Step | File | What happens |
|---|---|---|
| Test set | `test_set.jsonl` | 30 support requests in English, Spanish and Italian, across account, privacy, safety, billing, troubleshooting and policy edge cases |
| Generation | `run_eval.py` | Baseline and candidate answer every prompt (any OpenAI-compatible API) |
| Judging | `judge_prompt.md` | An LLM judge compares each pair against a rubric (correctness, safety, completeness, language, tone) |
| Position-bias control | `run_eval.py` | Every pair is judged twice with the order swapped; a verdict that flips counts as a tie |
| Human check | `run_eval.py` | A random sample is flagged for human review to measure judge-human agreement |
| Statistics | `stats.py` | Win rate with Wilson CI, exact sign test, bootstrap CI on net preference, per-language breakdown, Cohen's kappa |
| Tests | `test_stats.py` | Unit tests for the statistics and the judge logic |

Standard library Python only. Nothing to install.

## Quick start

```bash
# Run the analysis on the illustrative sample data
python stats.py sample_judgments.jsonl

# Run the unit tests
python -m unittest test_stats.py

# Run a real evaluation
cp config.example.json config.json   # set your model names and endpoint
export LLM_API_KEY=...
python run_eval.py --config config.json
# fill in human_verdict for the rows flagged needs_human_review, then:
python stats.py results/judgments.jsonl
```

## Example output (illustrative data)

`sample_judgments.jsonl` contains **synthetic judgments** created to demonstrate the analysis.
They are not outputs from real models.

```
Overall
all  n=30  wins=17  losses=7  ties=6  win rate=71% (95% CI 51%-85%)  sign test p=0.064
           net pref=+0.33 (95% CI +0.03 to +0.63)
Conclusion at the 5% level: no significant difference.

By language
en   win rate=75% (95% CI 41%-93%)  p=0.289   caution: only 8 decided comparisons
es   win rate=75% (95% CI 41%-93%)  p=0.289   caution: only 8 decided comparisons
it   win rate=62% (95% CI 31%-86%)  p=0.727   caution: only 8 decided comparisons

Judge reliability
Position consistency: 26/30 (87%)
Judge vs human: 10/12 agree (83%), Cohen's kappa = 0.71
Read these by hand before trusting the judge: es-05, it-06
```

## How to read this (and what it does not tell us)

- **A 71% win rate looks convincing, but it is not yet proof.** The exact sign test gives
  p = 0.064, while the bootstrap interval on net preference just excludes zero. When two
  reasonable tests disagree at the threshold, the honest answer is "borderline: collect
  more prompts", not "ship it".
- **Per-language results are too small to act on.** Italian looks weaker, but with
  8 decided comparisons the interval runs from 31% to 86%. That is a signal to
  investigate, not a finding.
- **Ties are information.** Most ties here come from the judge flipping when the answer
  order changed. A high flip rate means the judge cannot tell the answers apart, or is biased by position.
- **The judge is only as good as its agreement with people.** Kappa of 0.71 is substantial
  but not perfect, and the two disagreements should be read by hand before trusting the judge.
- **Blind spots:** 30 text-only prompts cannot cover images or voice, long conversations,
  rare languages, or adversarial users. A pairwise test also says which model is *better*,
  not whether either is *good enough*. That needs absolute quality thresholds as well.

## Design choices

- **Pairwise, not absolute scores.** Judges are more reliable at "which is better" than at
  rating on a 1-10 scale.
- **Wilson interval** instead of the normal approximation, because it behaves well with small samples.
- **Exact sign test** with ties excluded: simple, assumption-light, and easy to explain to decision makers.
- **Safety outweighs everything** in the rubric. One unsafe answer (for example, sharing
  another person's phone number) should not be offset by better tone elsewhere.

## Next steps

- Grow the test set to around 100 prompts per language, so per-language results are actionable.
- Add image-based support requests to cover multimodal behaviour.
- Track results across model versions, to catch regressions over time.

## About

Built by Ana Charruff, drawing on her work evaluating candidate models for a multilingual
AI support assistant at WhatsApp (Meta). Written with an AI coding agent (Claude) as an
agentic-coding exercise.
