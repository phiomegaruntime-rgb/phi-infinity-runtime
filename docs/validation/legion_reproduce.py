"""M by Massimiliano Brighindi. Offline check of the Legion #190 vote estimator.
Usage: python legion_reproduce.py original_ladder.py patched_ladder.py
Run only on trusted source. No Legion imports or model calls.
"""
import ast
import hashlib
import itertools
import math
import platform
import random
import re
import statistics
import sys
import time
from collections import Counter
from fractions import Fraction
from pathlib import Path

def load(source):
    names = {'canonical', 'vote_score', 'vote_at', '_exact_vote_at', '_validate_votes', 'interpolate'}
    src = ast.parse(source)
    src.body = [f for f in src.body if isinstance(f, ast.FunctionDef) and f.name in names]
    ns = globals().copy()
    exec(compile(src, '<trusted ladder.py>', 'exec'), ns)
    return ns

if not __debug__:
    sys.exit('Please enable assertions.')
a, b = [Path(s).read_bytes() for s in sys.argv[1:]]
assert hashlib.sha256(a).hexdigest() == 'ecab68f09fb565fbf1a1a4cc49db3045be7bae40aab5753b6503a5368d17675c'
assert hashlib.sha256(b).hexdigest() == 'a0d658434a522a14104341bd07e772d7c82ba3a0e10259e831e08eab4c7ba10c'
old, new = load(a), load(b)
orig = old['vote_at']
vote = new['vote_at']
exact = new['_exact_vote_at']
print(platform.python_version(), platform.machine())
pool = [('yes', True)] * 8 + [('no', False)] * 8
for v in (pool, pool[::-1]):
    print('upstream 16/8 seed 9, first', v[0][0], orig(v, 8, seed=9), 'patched',vote(v,8,seed=9))
    assert vote(v,8,seed=9)==0.5

# A second reference uses exact rational arithmetic on literal, pre-normalized labels.
def direct(v, n):
    total = Fraction(0)
    for sub in itertools.combinations(v,n):
        c = Counter(x for x,_ in sub if x is not None)
        if not c:
            continue
        top = max(c.values())
        winners = [x for x in c if c[x]==top]
        total += Fraction(sum(dict(sub)[x] for x in winners),len(winners))
    return float(total/math.comb(len(v),n))

symbols = [('x',True),('y',True),('z',False),(None,False)]
checks = 0
for m in range(1,9):
    for p in itertools.combinations_with_replacement(symbols,m):
        for n in range(1,m+1):
            expected = direct(p,n)
            assert exact(p,n)==expected
            checks+=1
print('Exhaustive four-symbol multiset / size pairs',checks)
# Independent enumeration for larger pools; also test order and seed invariance.
rng = random.Random(8416)
for i in range(24):
    p=rng.choices(symbols+[('u',False),('w',False)],k=16)
    n=5+i%7
    val=direct(p,n)
    assert vote(p,n)==val
    rng.shuffle(p)
    assert vote(p,n,seed=i+1)==val
print('24 larger pairs agree with independent enumeration and shuffled order.')
p=[('0.5',True)]*2+[('1/2',True)]*2+[('yes',True)]*4+[('no',False)]*4+[(None,False)]*8
assert vote(p,8)==float((1-Fraction(1,math.comb(20,8)))*Fraction(2,3))
assert vote([(None,False)]*16,8)==0
assert new['interpolate'](7.5,16,lambda n:vote(pool,n))==0.5
for p,n,d in [([('42',True),('$42$',False)],1,2000),(pool,17,2000),(pool,8,1)]:
    try:
        vote(p,n,draws=d)
    except ValueError:
        continue
    raise AssertionError('invalid input accepted')
p=pool*2+[(None,False)]
assert orig(p,8,seed=2)==vote(p,8,seed=2)
print('Equivalent fractions, blank votes, interpolation, invalid inputs and m=33 fallback OK.')
mixed = [(str(j),j in (0,3)) for j,f in enumerate([7,5,4,4,3,2,2,1,1,1]) for _ in range(f)] + [(None,False)]*2
for tag,v,n in [('balanced',pool,8),('mixed',mixed,16)]:
    print(tag, len(v), n, math.comb(len(v),n))
    for name,fn in [('upstream',orig),('patched',vote)]:
        times=[]
        for _ in range(5):
            t=time.perf_counter()
            result=fn(v,n,seed=9)
            times.append(time.perf_counter()-t)
        print(name,result,'median milliseconds',round(1000*statistics.median(times),3))

# Use the public score function with its real helpers and unique, completed
# rows. Only the export status constant is needed for this input.
from collections import defaultdict
from types import SimpleNamespace
export = SimpleNamespace(UNSETTLED={'pending','preparing','launching','running','draining'})
def load_score(source):
    ns=load(source)
    names={'_number','_runs','score','pass_at','straggler','paired','_beta_fraction'}
    src=ast.parse(source)
    src.body=[f for f in src.body if isinstance(f,ast.FunctionDef) and f.name in names]
    exec(compile(src,'<ladder score>','exec'),ns)
    return ns['score']

def row(job,agent,ok,tokens):
    return dict(_source='fixture',task='x',job=job,agent=str(agent),trial='t1',
                tokens={'output':tokens},answer='yes' if ok else 'no',reward=int(ok))
solo=[row(str(i),0,i<8,10) for i in range(16)]
team=[row('team',i,i<2,80) for i in range(4)]
for tag, source in [('upstream',a),('patched',b)]:
    scorer=load_score(source)
    for rows in (solo,solo[::-1]):
        r=scorer(team,rows,size=4,seed=0)
        print(tag,'team, vote_N, vote_n_B, level:',*[r[k] for k in ('team','vote_N','vote_n_B','level')])
        assert r['axes']['output']['n_B']==8 and r['vote_N']==.5 and r['team']==.5
        if tag=='patched':
            assert r['vote_n_B']==.5
