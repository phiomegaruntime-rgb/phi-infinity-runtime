"""Reproduce the conditional BM25 bounds for LeanExplore Bench.

Analysis by Massimiliano Brighindi using M. AI assisted scripting, execution
and verification. This file is a case-specific audit of saved runs.

Inputs: Asher and Pellegrino, LeanExplore Bench (arXiv:2612.00494v1).
Get the public dataset at the pinned Hugging Face revision:
https://huggingface.co/datasets/project-numina/lean-explore-bench/tree/b57a1b2d03d9f1b6737fe1893299ac6b2d5c1962

Pass the dataset directory (with queries/ and runs/) as the first argument:
    python leanexplore_bm25_audit.py DATA_DIRECTORY --csv per_query.csv

Python 3.10+ and the standard library are sufficient. Input files are the
development and test query JSONL files and the six saved run JSONL files.
Expected output includes the minimum 436 favorable judgments for BM25 to
strictly overtake hosted LeanExplore, and ceilings of 89.101888 overall
and 91.437500 for natural language, on a 0–100 MRR@10 scale.

M reference: Massimiliano Brighindi, M. Meccanica relazionale della realtà,
Trattato unitario, 2 December 2026, sections 3–4. In this application,
trace the score to its query, rank and relevance conditions; hold the
comparators' first relevant ranks (including misses) fixed; change only
judgments that can improve BM25 without violating that condition.
An unlabelled candidate is a hypothetical possibility, not a confirmed
relevant result. The bounds apply to these queries and saved runs.

The official scoring code used for a separate numerical cross-check was
lean-explore/lean-explore-bench at 92e77cdea115dd27dc5ef1d0a365b09e50b0a86d.
"""
import argparse
import csv
import json
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path

POOLED = ("leanexplore", "octosearch", "leansearch", "leanfinder", "lumen")
BUCKETS = ("names and keywords", "natural language", "formal", "real questions")
RECIPROCAL = {rank: Fraction(1, rank) for rank in range(1, 11)}


def rows(path):
    records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    index = {row["id"]: row for row in records}
    assert len(index) == len(records), path
    return index


def mrr(documents, relevant):
    return next((RECIPROCAL[rank] for rank, doc in enumerate(documents, 1)
                 if doc in relevant), Fraction(0))


def candidates(documents, grades, prefix_exclusions):
    """Judgments that can raise RR, deduplicated at their first rank."""
    eligible = {}
    for rank, doc in enumerate(documents, 1):
        if grades.get(doc, 0) >= 2:
            break
        if doc not in grades and doc not in prefix_exclusions:
            eligible.setdefault(doc, rank)
    return eligible


def improvement_budget(gains, gap):
    """Smallest count of new positive judgments that could strictly close a gap."""
    if gap < 0:
        return 0
    accumulated = Fraction(0)
    for count, gain in enumerate(sorted(gains, reverse=True), 1):
        accumulated += gain
        if accumulated > gap:
            return count
    return None


def verify_small_examples():
    grades = {"known": 3, "weak": 1}
    docs = ["a", "weak", "b", "b", "known"]
    assert candidates(docs, grades, {"a"}) == {"b": 3}
    for prefix in (set(), {"a"}, {"b"}, {"a", "b"}):
        admissible = list(candidates(docs, grades, prefix))
        possible = [
            mrr(docs, {"known", *extra})
            for size in range(len(admissible) + 1)
            for extra in combinations(admissible, size)
        ]
        assert min(possible) == Fraction(1, 5)
        assert max(possible) == mrr(docs, {"known", *admissible})
        assert mrr([], {"known", *admissible}) == 0
    assert improvement_budget([Fraction(1, 2), Fraction(1, 3)], Fraction(1, 2)) == 2
    assert improvement_budget([Fraction(1, 2)], Fraction(1, 2)) is None


def audit(data, output):
    queries = rows(data / "queries/test.jsonl")
    dev = rows(data / "queries/development.jsonl")
    assert set(queries).isdisjoint(dev)
    assert Counter(q["bucket"] for q in queries.values()) == dict.fromkeys(BUCKETS, 640)
    runs = {e: rows(data / f"runs/{e}.jsonl") for e in ("bm25", *POOLED)}
    for run in runs.values():
        assert run.keys() == queries.keys() | dev.keys()
        assert all(len(entry["documents"]) <= 10 for entry in run.values())
    results = []
    for qid, query in queries.items():
        grades = {answer["name"]: answer["grade"] for answer in query["answers"]}
        assert len(grades) == len(query["answers"])
        relevant = {name for name, grade in grades.items() if grade >= 2}
        docs = {engine: run[qid]["documents"] for engine, run in runs.items()}
        scores = {engine: mrr(documents, relevant) for engine, documents in docs.items()}
        inferred_exclusions = set()
        for engine in POOLED:
            for doc in docs[engine]:
                if doc in relevant:
                    break
                inferred_exclusions.add(doc)
        candidates_public = candidates(docs["bm25"], grades, set())
        candidates_protocol = candidates(docs["bm25"], grades, inferred_exclusions)
        upper_public = mrr(docs["bm25"], relevant | candidates_public.keys())
        upper_protocol = mrr(docs["bm25"], relevant | candidates_protocol.keys())
        assert scores["bm25"] <= upper_protocol <= upper_public <= 1
        results.append({
            "id": qid, "bucket": query["bucket"], "form": query["form"],
            **scores, "upper_public": upper_public, "upper_protocol": upper_protocol,
            "n_candidates_public": len(candidates_public),
            "n_candidates_protocol": len(candidates_protocol),
            "first_protocol_candidate": next(iter(candidates_protocol), ""),
            "rank_of_first_candidate": next(iter(candidates_protocol.values()), ""),
        })

    if output:
        with output.open("w", newline="") as file:
            csv_output = csv.DictWriter(file, results[0].keys())
            csv_output.writeheader()
            csv_output.writerows(results)
    for label in (*BUCKETS, "all"):
        group = [r for r in results if label == "all" or r["bucket"] == label]
        metrics = ("bm25", "upper_public", "upper_protocol", *POOLED)
        totals = {metric: sum(r[metric] for r in group) for metric in metrics}
        print(label.replace(" ", "_"), len(group))
        print("  " + " ".join(f"{m}={float(100 * totals[m] / len(group)):.6f}" for m in metrics))
        print("  potential_pairs_public={} potential_pairs_protocol={} queries_with_possible_gain={}".format(
            sum(r["n_candidates_public"] for r in group),
            sum(r["n_candidates_protocol"] for r in group),
            sum(r["upper_protocol"] > r["bm25"] for r in group),
        ))
        budgets = {e: improvement_budget(
            [r["upper_protocol"] - r["bm25"] for r in group],
            totals[e] - totals["bm25"],
        ) for e in POOLED}
        print(f"  minimum_favorable_judgments_to_overtake={budgets}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--csv", type=Path)
    arguments = parser.parse_args()
    verify_small_examples()
    audit(arguments.data, arguments.csv)
