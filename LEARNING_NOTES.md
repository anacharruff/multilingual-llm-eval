# Learning notes: how this project works, in plain language

Read this before an interview. For each file: what it does, and the question you are likely to be asked.

## run_eval.py: running the evaluation

1. **`load_jsonl`** reads the test set. JSONL means one JSON object per line, the same idea as the JSON test configs you edited at Meta.
2. **`chat`** sends a prompt to a model through an HTTP request and returns the answer. It works with any provider that copies the OpenAI format.
3. For every prompt, both models answer. Then the judge compares them **twice**: baseline first, then candidate first.
4. **`combine`** merges the two judge passes. If the judge picks the same model both times, that model wins. If its choice flips when the order flips, it's a tie, because the judge was reacting to position, not quality.
5. A random 12 prompts are flagged for **human review**, so you can measure how often the judge agrees with people.

*Likely question: "Why judge twice?"* LLM judges often prefer whichever answer they see first. Swapping the order and counting flips as ties removes that bias, and the flip rate tells you how reliable the judge is.

## stats.py: can we trust the result?

- **Win rate with a Wilson interval.** 17 wins out of 24 decided comparisons is 71%. The 95% interval (51% to 85%) shows the plausible range given only 24 data points. Wilson is used because the textbook formula misbehaves with small samples.
- **Sign test.** Assume both models are equally good, so each comparison is a coin flip. How likely are 17 or more heads out of 24, in either direction? That probability is the p-value (0.064 here). Below 0.05 counts as significant.
- **Bootstrap.** Resample the 30 prompts with replacement 5,000 times and recompute the net preference each time. The middle 95% of those results is the confidence interval. No formula needed, just simulation.
- **Per-language breakdown** with a warning under 20 decided comparisons. Small groups produce dramatic-looking numbers that mean little.
- **Cohen's kappa** measures judge-human agreement corrected for luck. 0 means chance level, 1 means perfect agreement, and above about 0.6 is usually called substantial.

*Likely question: "Your two tests disagree. What do you conclude?"* The result is borderline. I wouldn't ship on this evidence. I'd add prompts, especially in the weakest language, and rerun. This is the "blindly trusting numbers" point in the BFL posting.

## test_stats.py: tests

Small checks that the statistics give known answers. For example, 9 wins and 1 loss should give p = 22/1024. Run them with `python -m unittest test_stats.py`.

*Likely question: "Why write tests for an eval?"* If the scoring code has a bug, every decision built on it is wrong. Evals are infrastructure and deserve the same care as product code.

## Things to try yourself when you're back

1. Run `python stats.py` and change a few verdicts in `sample_judgments.jsonl`. Watch how the p-value moves.
2. Ask a coding agent to add a fourth language, then check its work.
3. Run a real comparison between two small models with your own API key, and replace the illustrative data with real results.
