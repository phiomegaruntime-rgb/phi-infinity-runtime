"""Independent 32-choose-16 oracle. Each leaf is a complete category histogram."""
import math
from fractions import Fraction
sizes=[7,5,4,4,3,2,2,1,1,1,2]  # last bucket is blank
counts=[0]*len(sizes)
den=math.lcm(*range(1,len(sizes)))
mass=gain=leaves=0
def visit(i,left,weight):
    global mass,gain,leaves
    if i==len(sizes):
        assert left==0
        leaves+=1
        mass+=weight
        voted=counts[:-1]
        peak=max(voted)
        if peak:
            winners=[index for index,k in enumerate(voted) if k==peak]
            gain+=weight*(den//len(winners))*sum(k in (0,3) for k in winners)
        return
    for k in range(max(0,left-sum(sizes[i+1:])),min(left,sizes[i])+1):
        counts[i]=k
        visit(i+1,left-k,weight*math.comb(sizes[i],k))
visit(0,16,1)
assert mass==math.comb(32,16)
score=Fraction(gain,den*mass)
print('Histogram enumeration:', leaves,'histograms,',mass,'subsets,',score,float(score))
