"""Check coverage and conflicting keys before using a FluSight admissions snapshot.
Usage: python controllo_pubblicazione.py FILE.csv YYYY-MM-DD [--json]
Exit code 2 means review coverage or conflicting duplicate values.
Missing observations are kept distinct from reported zeros.
"""
import csv
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

STATES = set("01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56".split())
EXPECTED = STATES | {'US','72'}
def check(path,latest):
    if latest.weekday()!=5:
        raise ValueError('Pass the Saturday ending the surveillance week.')
    weeks=[latest.isoformat(),(latest-timedelta(days=7)).isoformat()]
    recorded = {w:defaultdict(list) for w in weeks}
    with open(path,newline='') as f:
        for row in csv.DictReader(f):
            if row['date'] in recorded:
                recorded[row['date']][row['location']].append(row['value'])
    summary={}
    for week,items in recorded.items():
        missing=sorted(EXPECTED-items.keys())
        conflicts={k:sorted(set(v)) for k,v in sorted(items.items()) if len(set(v))>1}
        repeated=sorted(k for k,v in items.items() if len(v)>1 and len(set(v))==1)
        unknown=sorted(k for k,v in items.items() if any(x in ('','NA') for x in v))
        unexpected=sorted(items.keys()-EXPECTED)
        summary[week]=dict(expected=len(EXPECTED),rows=sum(map(len,items.values())),
                           present=len(EXPECTED & items.keys()),missing=missing,
                           missing_or_na_count=len(set(missing)|set(unknown)),
                           conflicts=conflicts,identical_duplicates=repeated,reported_na=unknown,unexpected=unexpected)
    # REVIEW requests inspection. It does not infer that a missing jurisdiction had zero admissions.
    review=any(v['missing'] or v['conflicts'] or v['reported_na'] or v['identical_duplicates'] or v['unexpected'] for v in summary.values())
    return {'status':'REVIEW' if review else 'PASS','weeks':summary}
if __name__=='__main__':
    result=check(Path(sys.argv[1]),date.fromisoformat(sys.argv[2]))
    print(json.dumps(result,indent=2))
    sys.exit(2 if result['status']=='REVIEW' else 0)
