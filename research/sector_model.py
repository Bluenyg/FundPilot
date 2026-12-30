"""Time-split 20-NAV-day direction model. No headlines are backfilled into NAV history."""
from datetime import date,timedelta
from collections import defaultdict
import json
import numpy as np
from backend.warehouse import warehouse, stamp, dump, audit

VERSION='peer-logit-1'
def features(history,groups):
    samples=[]; cross=defaultdict(list)
    for k,rows in history.items():
        if len(rows)<61:continue
        days=[r[0] for r in rows]
        changes=np.array([r[1] for r in rows],float)/100
        if not np.isfinite(changes).all() or np.min(changes)<=-1:continue
        z=np.log1p(changes); path=z.cumsum()
        rolling=np.lib.stride_tricks.sliding_window_view(z,20).std(axis=1)
        peak=np.lib.stride_tricks.sliding_window_view(path,60).max(axis=1)
        for i in range(60,len(rows)):
            t=days[i]
            x=[path[i]-path[i-n] for n in (5,20,60)]
            x.extend([rolling[i-19],path[i]-peak[i-59]])
            cross[groups[k],t].append(x[1])
            end,y=(days[i+20],int(path[i+20]>path[i])) if i+20<len(rows) else (None,None)
            if i%5==0 and end or i==len(rows)-1:
                samples.append((k,t,end,y,x))
    peers={key:(float(np.median(v)),sum(a>0 for a in v)/len(v)) for key,v in cross.items()}
    for k,t,end,y,x in samples:
        med,width=peers[groups[k],t]
        x.extend([med,width,x[1]-med])
    return samples

def estimate(train,other):
    a=np.array([r[-1] for r in train])
    mu=a.mean(0);std=a.std(0).clip(1e-6)
    def design(x):
        return np.column_stack([np.ones(len(x)),np.clip((x-mu)/std,-5,5)])
    x=design(a);y=np.array([r[3] for r in train],float)
    weights=np.zeros(x.shape[1])
    penalty=np.diag([0.]+[len(y)*.003]*(len(weights)-1))
    def sigmoid(a):return 1/(1+np.exp(-a.clip(-25,25)))
    for _ in range(15):
        p=sigmoid(x@weights)
        h=(x.T*(p*(1-p)))@x+penalty
        step=np.linalg.solve(h,x.T@(p-y)+penalty@weights)
        weights-=step
        if np.max(abs(step))<1e-7:break
    return sigmoid(design(np.array([r[-1] for r in other]))@weights)

def fit(history,groups):
    samples=features(history,groups)
    current=[r for r in samples if r[2] is None]
    if not current:raise ValueError('no usable NAV history')
    asof=min(r[1] for r in current)
    split=str(date.fromisoformat(asof)-timedelta(days=540))
    known=[r for r in samples if r[2] and r[2]<asof]
    train=[r for r in known if r[2]<split]
    # Within each product, evaluate on non-overlapping forward windows.
    val=[];last={}
    for r in known:
        if r[1]>=split and r[1]>=last.get(r[0],''):
            val.append(r);last[r[0]]=r[2]
    if len(val)<100 or len(train)<500:raise ValueError('insufficient validation sample')
    p=estimate(train,val)
    truth=np.array([r[3] for r in val])
    rates=defaultdict(list)
    for r in train:rates[r[0]].append(r[3])
    prior=float(np.mean([r[3] for r in train]))
    base=np.array([(sum(rates[r[0]])+20*prior)/(len(rates[r[0]])+20) for r in val])
    brier=float(np.mean((p-truth)**2));ref=float(np.mean((base-truth)**2))
    pooled=float(np.mean((truth-prior)**2))
    stats=dict(split=split,until=asof,n=len(val),train=len(train),brier=round(brier,5),base=round(ref,5),pooled=round(pooled,5),enabled=brier<min(ref,pooled))
    scores=estimate(known,current)
    return stats,[(r[0],r[1],round(float(s),4)) for r,s in zip(current,scores)]

def run():
    with warehouse() as c:
        c.execute('create table if not exists sector_model(code text,day text,version text,body text,primary key(code,day,version))')
        items={k:json.loads(info) for k,info in c.execute('select code,info from fund')}
        if all(c.execute('select 1 from sector_model where code=? and day=? and version=?',(k,x['day'],VERSION)).fetchone() for k,x in items.items()):return
        hist={k:c.execute('select day,change from navs where code=? and day<=? order by day',(k,x['day'])).fetchall() for k,x in items.items()}
    stats,results=fit(hist,{k:v['group'] for k,v in items.items()})
    with warehouse() as c:
        ts=stamp()
        c.executemany('insert or replace into sector_model values(?,?,?,?)',[(k,d,VERSION,dump(dict(**stats,asof=d,generated=ts,score=s))) for k,d,s in results])
    audit('sector','ok',stats)
    print(len(results),stats)
if __name__=='__main__':
    try:run()
    except Exception as e:
        audit('sector','failed',str(e)[:240]);raise
