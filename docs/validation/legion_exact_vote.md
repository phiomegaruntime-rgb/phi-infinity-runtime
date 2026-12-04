# Exact majority-vote scores for Hugging Face Legion
Independent contribution by Massimiliano Brighindi using [M](https://m-method-openmm-brighindi.saltydormouse3.chatgpt.site/). AI assisted with implementation and execution.

4 December 2026 · [Hugging Face Legion proposal](https://github.com/huggingface/legion/issues/190)

Lewis Tunstall proposed exact answer-count voting. He implemented the original ladder in [Legion PR 238](https://github.com/huggingface/legion/pull/238). This package offers a candidate exact branch for the recommended pool sizes. It implies no endorsement or acceptance by the project.

[Candidate patch](legion-190.patch) · [Reproducer](legion_reproduce.py) · [Independent 32-vote check](legion_check32.py) · [Measured results](legion_results.txt)

**One check.** Try the project's own balanced pool before and after applying the patch.

```python
from legion.ladder import vote_at
v = [('yes', True)] * 8 + [('no', False)] * 8
print(vote_at(v, 8, seed=9), vote_at(v[::-1], 8, seed=9))
# Original     0.48725  0.51275
# Proposed     0.5      0.5
```

## What M tests
Keep the task, candidate answers, judgments, budget and random seed fixed. Reverse only the row order. The multiset is unchanged, so the exhaustive score must be unchanged. Legion deliberately samples beyond 2,000 combinations. A fixed seed selects positions, which can represent different answers after reversal. Neither a defective answer key nor systematic bias follows from this.

## Results
In the project's balanced 16-vote fixture the two estimates are 48.725% and 51.275% at seed 9, versus 50% exactly. A constructed four-agent team ties at 50%. Using score with task x, 16 solo rows, default seed 0, size 4 and token-budget ratio 8, vote_N stays at 50% while vote_n_B moves from 50.225% to 49.775%. This changes the sign of the team margin. The ladder level stays at 0. Both estimates are exactly 50% after the change. No training run, production impact, improved model or advantage of M over ordinary review was established.

The proposed algorithm matched exhaustive counts for 3,168 small pool/size pairs and 24 larger ones. A separate enumeration of 99,620 histograms matched the answer for a mixed pool with 601,080,390 subsets of size 16. In that example the median elapsed time on CPU was 353 ms with 2,000 draws and 0.79 ms with exact counting.

## Why the count is exact
A choice of j rows from an answer group of size b has multiplicity C(b,j). For every partial selection, track how many slots it uses, the highest count of any nonblank answer and the number of groups tied for that count. Selections with the same state can be combined. Keep their multiplicity and the sum of their correct tied leaders. A larger count replaces the leaders, a positive equal count joins them, and a smaller count leaves them unchanged. Weight each transition by C(b,j). Credit at a terminal state is the sum of correct leaders divided by the number of leaders. A blank occupies a slot and cannot win. Divide total credit by C(m,n), which includes all-blank selections. Arithmetic is rational up to the final float conversion.
The cap of 32 confines the change to the proposed pool sizes and smaller pools. It is a design choice, not a measured performance boundary. Existing small enumeration, conflicting-label checks, interpolation and the larger-pool fallback remain intact.

## Reproduce offline
Use an unmodified working copy of huggingface/legion at 8eb5cc0feee342bc3f91bb06917a0603eb2923b9. Place the patch and both Python scripts at the root of that disposable working copy and run:

    git show HEAD:src/legion/ladder.py > original.py
    git apply --check legion-190.patch
    git apply legion-190.patch
    python3 legion_reproduce.py original.py src/legion/ladder.py
    python3 legion_check32.py

Use trusted source only. The script runs selected function definitions without importing Legion dependencies. For the score fixture, only the export status constant is supplied locally. The script checks SHA-256 digests of both versions before loading them. See legion_results.txt for actual outputs on Python 3.12.16, x86_64. Timings are medians of five consecutive calls per implementation on a single CPU environment. Timings vary. The full Legion installation, CLI and CI remain untested. In a configured checkout, run the project's lint and full test suite before merging.

## Check on existing Legion runs
With 16 runs, `vote_N` at N = 4 is already exhaustive. `vote_n_B` can use the sample for `4 < n_B < 12` because k = 5 through 11 exceed the limit. For 32 runs, integer sizes 3 through 29 exceed the limit.
No new agent runs are needed. Use the same completed exports, threshold, seed and settings before and after applying the patch. In a configured environment, run the following twice, saving the two outputs separately.

    legion ladder --team team/index.jsonl --solo solo/index.jsonl --size 4 --seed 0 --json

For each shared task compare vote_n_B, vote_N and the sign of team minus vote_n_B. Confirm that the pool size, budget axes, team, v1 and pass_n_B do not change. Report any shift in the aggregate estimate, paired test and ladder level, including no change. The experiment README describes run exports to a private bucket. No such exports were used here.
