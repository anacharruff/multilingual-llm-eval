"""Run a pairwise LLM evaluation: baseline model vs candidate model.

Steps
1. Both models answer every prompt in the test set.
2. A judge model compares the two answers twice, with the order swapped,
   so a preference that flips with position counts as a tie.
3. A random sample is flagged for human review, to check the judge.

Usage
    export LLM_API_KEY=...
    python run_eval.py --config config.json

Works with any OpenAI-compatible chat completions endpoint.
Standard library only: no packages to install.
"""

import argparse
import json
import os
import random
import re
import urllib.request
from pathlib import Path


def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def chat(cfg, model, messages, temperature=None):
    """Call an OpenAI-compatible /chat/completions endpoint and return the text."""
    body = {
        "model": model,
        "messages": messages,
        "temperature": cfg["temperature"] if temperature is None else temperature,
        "max_tokens": cfg["max_tokens"],
    }
    req = urllib.request.Request(
        cfg["api_base"].rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ[cfg["api_key_env"]],
        },
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.load(resp)
    return data["choices"][0]["message"]["content"].strip()


def parse_verdict(text):
    """Pull the winner out of the judge's JSON reply. Unreadable replies count as a tie."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            winner = json.loads(match.group(0)).get("winner", "tie")
            if winner in ("A", "B", "tie"):
                return winner
        except json.JSONDecodeError:
            pass
    return "tie"


def combine(first, swapped):
    """Merge the two judge passes into one verdict for the candidate model.

    first:   verdict with baseline as A, candidate as B
    swapped: verdict with candidate as A, baseline as B
    Returns "candidate", "baseline" or "tie".
    """
    first_pick = {"A": "baseline", "B": "candidate"}.get(first, "tie")
    swapped_pick = {"A": "candidate", "B": "baseline"}.get(swapped, "tie")
    if first_pick == swapped_pick:
        return first_pick
    return "tie"  # the judge changed its mind when the order changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json")
    args = parser.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    template = Path(cfg["judge_prompt"]).read_text(encoding="utf-8").split("---", 1)[1]
    items = load_jsonl(cfg["test_set"])
    rng = random.Random(cfg["random_seed"])
    human_ids = set(rng.sample([i["id"] for i in items], cfg["human_sample_size"]))

    out_path = Path(cfg["output"])
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as out:
        for item in items:
            messages = [
                {"role": "system", "content": cfg["system_prompt"]},
                {"role": "user", "content": item["prompt"]},
            ]
            baseline = chat(cfg, cfg["baseline_model"], messages)
            candidate = chat(cfg, cfg["candidate_model"], messages)

            def judge(a, b):
                prompt = (template.replace("{language}", item["language"])
                          .replace("{prompt}", item["prompt"])
                          .replace("{answer_a}", a)
                          .replace("{answer_b}", b))
                return parse_verdict(chat(cfg, cfg["judge_model"],
                                          [{"role": "user", "content": prompt}],
                                          temperature=0.0))

            first = judge(baseline, candidate)
            swapped = judge(candidate, baseline)
            record = {
                "id": item["id"],
                "language": item["language"],
                "category": item["category"],
                "baseline_answer": baseline,
                "candidate_answer": candidate,
                "judge_first": first,
                "judge_swapped": swapped,
                "verdict": combine(first, swapped),
                "needs_human_review": item["id"] in human_ids,
                "human_verdict": None,
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(f"{item['id']}: {record['verdict']}")

    print(f"\nSaved {len(items)} judgments to {out_path}.")
    print("Fill in human_verdict for the flagged rows, then run: python stats.py " + str(out_path))


if __name__ == "__main__":
    main()
