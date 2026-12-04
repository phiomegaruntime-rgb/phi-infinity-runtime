"""When does longer context help? A paired LoCoMo cost audit, v1.0.

M by Massimiliano Brighindi. AI-assisted implementation and execution.
Input: Vitalii Cherepanov, https://doi.org/10.5281/zenodo.23040523
Original benchmark: https://aclanthology.org/2024.acl-long.747/
Run: python3 locomo_cost_audit.py jss-data.zip conversations.csv
Uses the stored judgments. No new model or judge calls.
Positive gain means fewer weighted errors with longer context.
Costs apply to question groups. They do not measure abstention costs.
"""
import csv
import sqlite3
from collections import defaultdict
from hashlib import sha256
import hashlib
import json
import sys
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile


ARCHIVE_SHA256 = "54876f5af8e059e72014112510e51be875551fb1185745d744b5a9e89ec0cc5c"
BEFORE = "context-v14/locomo-anchor-qa/answers.jsonl"
AFTER = "context-v14/locomo-qa/answers.jsonl"


def load(archive, name):
    rows = [json.loads(line, parse_float=Decimal) for line in archive.read(name).splitlines()]
    by_id = {row["id"]: row for row in rows}
    assert len(rows) == len(by_id) == 1986
    return by_id


def tally(pairs):
    return Counter((a["category"] == 5, a["correct"], b["correct"]) for a, b in pairs)


def deltas(counts):
    groups = []
    for adversarial in (False, True):
        n = sum(count for key, count in counts.items() if key[0] == adversarial)
        gain = counts[adversarial, False, True]
        loss = counts[adversarial, True, False]
        groups.append((n, gain, loss))
    return groups


def crossover(groups):
    (yes_total, yes_gain, yes_loss), (no_total, no_gain, no_loss) = groups
    yes_delta = Fraction(yes_gain - yes_loss, yes_total)
    no_delta = Fraction(no_gain - no_loss, no_total)
    assert yes_delta > 0 > no_delta
    return yes_delta / (yes_delta - no_delta)


def pooled(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == ARCHIVE_SHA256
    with ZipFile(path) as archive:
        before, after = load(archive, BEFORE), load(archive, AFTER)
    assert before.keys() == after.keys()
    pairs = [(before[key], after[key]) for key in sorted(before)]
    fields = ("id", "conversation", "question", "category", "gold", "anchor_ids")
    for a, b in pairs:
        assert all(a[field] == b[field] for field in fields)
        assert a["hit_ids"] == a["anchor_ids"]
        assert set(b["anchor_ids"]).issubset(b["hit_ids"])
        assert type(a["correct"]) is type(b["correct"]) is bool
        assert a["error"] is None and b["error"] is None

    results = deltas(tally(pairs))
    assert results == [(1540, 156, 57), (446, 26, 95)]
    threshold = crossover(results)
    assert (1 - threshold) * Fraction(99, 1540) - threshold * Fraction(69, 446) == 0
    assert Fraction(99 - 69, 1986) > 0
    assert Fraction(99 - 2 * 69, 1986) < 0

    # A separate row-by-row accumulation validates the confusion-table arithmetic.
    for i, size in enumerate((1540, 446)):
        group = [(a, b) for a, b in pairs if (a["category"] == 5) == bool(i)]
        sums = [sum(pair[col]["correct"] for pair in group) for col in (0, 1)]
        assert len(group) == size and sums[1] - sums[0] == results[i][1] - results[i][2]
        print(f"group {i}: {sums[0]}/{size} -> {sums[1]}/{size}")
    print(f"pooled: {sum(a['correct'] for a, _ in pairs)} -> {sum(b['correct'] for _, b in pairs)} / 1986")
    print(f"crossover share: {threshold} = {float(threshold):.6%}")
    print(f"crossover cost ratio at original mix: {Fraction(99, 69)}")

    conversations = sorted({a["conversation"] for a, _ in pairs})
    assert len(conversations) == 10
    loo = [crossover(deltas(tally((a, b) for a, b in pairs if a["conversation"] != c)))
           for c in conversations]
    print(f"leave-one-conversation-out threshold: {float(min(loo)):.6%}..{float(max(loo)):.6%}")
    for p in (Fraction(1, 5), Fraction(3, 10), Fraction(2, 5)):
        change = (1 - p) * Fraction(99, 1540) - p * Fraction(69, 446)
        print(f"share={float(p):.0%}, accuracy delta={float(100 * change):+.4f} percentage points")
    for col in (0, 1):
        tokens = sum(pair[col]["input_tokens"] for pair in pairs)
        cost = sum(pair[col]["cost_usd"] for pair in pairs)
        print(f"config {col}: {tokens / len(pairs):.2f} mean input tokens; ${cost:.6f} logged cost")


def pair_runs(path):
    assert sha256(path.read_bytes()).hexdigest() == ARCHIVE_SHA256
    with ZipFile(path) as archive:
        short, long = load(archive, BEFORE), load(archive, AFTER)
    assert short.keys() == long.keys()
    pairs = [(short[key], long[key]) for key in short]
    key_fields = ("id", "conversation", "category", "question", "gold", "anchor_ids")
    for a, b in pairs:
        assert all(a[field] == b[field] for field in key_fields)
        assert not a["error"] and not b["error"]
        for row in (a, b):
            assert row["judge"] in ("YES", "NO")
            assert row["correct"] == row["raw_correct"] == (row["judge"] == "YES")
            assert not row["guard_overruled"]
    return pairs


def totals(pairs):
    # Counts of all, answerable, unanswerable, gain on answerable, loss on
    # unanswerable, and incremental input tokens, respectively.
    rows = defaultdict(lambda: [0] * 6)
    for a, b in pairs:
        row = rows[a["conversation"]]
        row[0] += 1
        delta = int(b["correct"]) - int(a["correct"])
        if a["category"] == 5:
            row[2] += 1
            row[4] -= delta
        else:
            row[1] += 1
            row[3] += delta
        row[5] += b["input_tokens"] - a["input_tokens"]

    # Rebuild the result from separate short and long error totals in SQLite.
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE q (c, category, short, long, input_short, input_long)")
        db.executemany("INSERT INTO q VALUES (?, ?, ?, ?, ?, ?)", [
            (a["conversation"], a["category"], int(a["correct"]), int(b["correct"]),
             a["input_tokens"], b["input_tokens"]) for a, b in pairs
        ])
        sql_rows = {c: rest for c, *rest in db.execute("""
            SELECT c, COUNT(*), SUM(category<>5), SUM(category=5),
                SUM(category<>5 AND short=0)-SUM(category<>5 AND long=0),
                SUM(category=5 AND long=0)-SUM(category=5 AND short=0),
                SUM(input_long)-SUM(input_short)
            FROM q GROUP BY c
        """)}
    assert dict(rows) == sql_rows
    return dict(sorted(rows.items()))


def main(source, output):
    pairs = pair_runs(source)
    rows = totals(pairs)
    assert len(rows) == 10
    pooled = [sum(column) for column in zip(*rows.values())]
    assert pooled[:5] == [1986, 1540, 446, 99, 69]
    assert all(gain > 0 and loss > 0 and tokens > 0 for *_, gain, loss, tokens in rows.values())
    ratios = {c: Fraction(gain, loss) for c, (_, _, _, gain, loss, _) in rows.items()}
    assert (min(ratios.values()), max(ratios.values())) == (Fraction(1, 2), Fraction(5))
    margins = {c: gain - 2 * loss for c, (_, _, _, gain, loss, _) in rows.items()}
    assert sum(margins.values()) == -39
    assert sum(margin < 0 for margin in margins.values()) == 6
    assert sum(margin > 0 for margin in margins.values()) == 4
    assert all(sum(margins.values()) - margin < 0 for margin in margins.values())

    identical = [(a, b) for a, b in pairs if a["prediction"] == b["prediction"]]
    disagree = [a["id"] for a, b in identical if a["correct"] != b["correct"]]
    assert len(identical) == 103 and disagree == ["4:134"]
    without_identical = totals([(a, b) for a, b in pairs if a["prediction"] != b["prediction"]])
    without_margins = [gain - 2 * loss for _, _, _, gain, loss, _ in without_identical.values()]
    assert sum(without_margins) == -40
    assert sum(value < 0 for value in without_margins) == 6
    assert sum(value > 0 for value in without_margins) == 4

    with output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("conversation", "n", "n_answerable", "n_unanswerable", "answerable_gain",
                         "unanswerable_loss", "extra_input_tokens", "break_even_cost_ratio", "margin_r2"))
        for c, values in rows.items():
            writer.writerow((c, *values, str(ratios[c]), margins[c]))
    print(f"Pooled: {pooled}; r=2 net gain (long minus short): {sum(margins.values())}")
    print(f"Short wins in {[c for c, delta in margins.items() if delta < 0]}")
    print(f"Long wins in {[c for c, delta in margins.items() if delta > 0]}")
    print(f"Crossover range: {min(ratios.values())} to {max(ratios.values())}")
    print(f"Identical outputs: {len(identical)}; conflicting verdict IDs: {disagree}")
    print(f"Without identical outputs: total margin {sum(without_margins)}, same 6:4 split")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        sys.exit("Run with checks enabled: python3 locomo_cost_audit.py jss-data.zip new.csv")
    pooled(Path(sys.argv[1]))
    main(Path(sys.argv[1]), Path(sys.argv[2]))
