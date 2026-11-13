# FluSight admission data checks and reporting-time comparisons

Massimiliano Brighindi, with AI assistance. 13 November 2026.

A consumer of the FluSight admissions file can check the expected reporting week, missing jurisdictions and duplicate keys before calculating a trend. This case replays an incomplete file and the correction that the FluSight team published 28 minutes later.

## Reproducible historical case

For the week ending 31 January 2026, the version merged at 20:25:57 UTC on 4 February contained 11 of the 53 expected entries (50 states, DC, Puerto Rico and the US aggregate). For the preceding week it contained 48 distinct entries in 51 rows, with conflicting values for Iowa, Missouri and Puerto Rico.

The team's correction merged at 20:54:04 UTC. Both weeks then contained 53 unique entries. Whether any downstream consumer used the incomplete version is unknown.

| File | Latest week present | Previous week conflicting keys | Check |
| --- | --- | --- | --- |
| Incomplete version | 11 of 53 | 3 | REVIEW |
| Corrected version | 53 of 53 | 0 | PASS |

Sources are [PR 2823](https://github.com/cdcepi/FluSight-forecast-hub/pull/2823) and [PR 2826](https://github.com/cdcepi/FluSight-forecast-hub/pull/2826). The CSV path is `target-data/target-hospital-admissions.csv`, at commits `5520aeecacb9d1d1f1c2eb2bf3a87a2268a39de3` and `b95d802ce75f4b50f56f4c021c80d72128926c80`. The two-week extracts preserve the source CSV fields and rows.

The checker returns REVIEW for missing entries, reported NA values, duplicate keys or unexpected locations. PASS certifies these checks only. Counts may still be preliminary or incorrect. A publication delay, holiday or changed coverage can legitimately trigger REVIEW. The 53-entry expectation is specific to this dataset and period.

## Run the case

Download the checker and the two CSV extracts into one directory. Python 3.10 or later is sufficient.

```text
python controllo_pubblicazione.py episodio_problema.csv 2026-01-31
python controllo_pubblicazione.py episodio_riparato.csv 2026-01-31
```

The first command returns REVIEW and exit code 2. The second returns PASS and exit code 0. The expected output is in [episodio.json](episodio.json).

## M and the tested hypothesis

M prompted a reconstruction of the relation between admission, registration, data arrival and the time of observation. Missing access to a record does not establish a zero count. The same distinction motivated a comparison of two weeks observed at the same reporting age.

We tested 1,985 jurisdiction-week comparisons across the 2024-25 and 2025-26 seasons. Comparing both weeks at four days after their Saturday ending date reduced sign accuracy in both seasons. The ordinary comparison used the two weeks as represented together in the latest file. June snapshots supplied the revised-count reference.

| Season | Comparisons | Ordinary sign correct | Equal-age sign correct |
| --- | --- | --- | --- |
| 2024-25 | 867 | 805 | 777 |
| 2025-26 | 1,118 | 1,008 | 992 |

The signs disagreed in 157 cases. The ordinary sign was wrong in 62 of them (39.5%), compared with 110 of 1,828 cases where signs agreed (6.0%). At matched review volume, a retrospective ranking of changes closest to zero found almost as many errors. Automatic equal-age substitution is therefore unsupported by these results.

The analysis is retrospective. It covers 39 of 44 nominal Wednesdays, with missing weeks and jurisdictions excluded. State-week observations are dependent. June counts can be revised again. Four-week reporting-ratio corrections also failed to improve consistently across both seasons. These are measurements of historical sign agreement and data quality. Effects on forecast accuracy, hospital operations and patient outcomes remain unmeasured.

## Download the full verification

[Download M_FluSight_ricoveri_verifica.zip](M_FluSight_ricoveri_verifica.zip?raw=true) for all selected data snapshots, their commit manifest, the Italian report, frozen initial protocol, exploratory extension and calculations, including negative results. Run `python riproduci.py` after extraction to regenerate the tables offline.

This is an M-guided case study using standard data validation and arithmetic. Novelty and general superiority have not been established. The historical repair is credited to the FluSight team.

[FluSight data documentation](https://github.com/cdcepi/FluSight-forecast-hub/blob/main/target-data/README.md)
