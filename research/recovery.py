"""Cross-sectional LightGBM ranking. Purged walk-forward blocks on common NAV dates."""
from collections import defaultdict
import json
import numpy as np
from lightgbm import LGBMRanker
from scipy.stats import rankdata
from backend.warehouse import warehouse,stamp,dump,audit

VERSION="recovery-2"
HORIZON=20
# Returns and relative features use only changes through the signal date.
def samples(hist,groups,calendar):
    by_day=defaultdict(list)
    for code,records in hist.items():
        days=[r[0] for r in records]
        lookup={d:i for i,d in enumerate(days)}
        if len(days)<121:continue
        z=np.log1p(np.asarray([r[1] for r in records],float)/100)
        if not np.isfinite(z).all():continue
        path=z.cumsum()
        for i,t in enumerate(calendar):
            j=lookup.get(t,-1)
            if j<120:continue
            returns=[path[j]-path[j-n] for n in (1,3,5,10,20,60,120)]
            dd=[];positions=[]
            for n in (20,60,120):
                v=path[j-n+1:j+1]
                dd.append(path[j]-v.max())
                positions.append((path[j]-v.min())/max(1e-9,v.max()-v.min()))
            vol=[z[j-n+1:j+1].std() for n in (5,20,60)]
            x=returns+dd+positions+vol+[returns[2]-returns[4]/4,vol[0]/max(.0001,vol[1]),np.mean(z[j-19:j+1]>0)]
            end=None;ret=None
            # t is known only after the close. Enter no earlier than t+1.
            if i+21<len(calendar) and calendar[i+1] in lookup and calendar[i+21] in lookup:
                end=calendar[i+21]
                ret=float(np.expm1(path[lookup[end]]-path[lookup[calendar[i+1]]]))
            by_day[t].append(dict(code=code,x=x,end=end,ret=ret,low=bool(positions[1]<=.35 and np.expm1(dd[1])<=-.03)))
    for day,rows in by_day.items():
        xs=np.array([a['x'] for a in rows])
        ranks=rankdata(xs,axis=0)/len(rows)
        peers=defaultdict(list)
        for row in rows:peers[groups[row['code']]].append(row['x'][4])
        for row,rank in zip(rows,ranks):
            v=peers[groups[row['code']]]
            row['x'].extend([float(np.median(v)),float(np.mean(np.array(v)>0)),row['x'][4]-np.median(v)])
            row['x'].extend(rank)
    return by_day

def train(data,dates,before):
    x=[];y=[];sizes=[]
    for d in dates:
        rows=[r for r in data.get(d,[]) if r['end'] and r['end']<before]
        if len(rows)<10:continue
        x.extend(r['x'] for r in rows)
        rel=rankdata([r['ret'] for r in rows])
        y.extend(np.minimum(4,np.floor((rel-1)*5/len(rows))).astype(int));sizes.append(len(rows))
    if len(sizes)<50:raise ValueError('insufficient past ranking groups')
    clf=LGBMRanker(objective='lambdarank',n_estimators=55,num_leaves=9,learning_rate=.045,min_child_samples=60,reg_lambda=3,
        colsample_bytree=.8,verbosity=-1,n_jobs=2,random_state=42,deterministic=True,force_col_wise=True)
    clf.fit(np.array(x),np.array(y),group=sizes)
    return clf,len(y)

def scores(model,rows):
    return model.booster_.predict(np.array([r['x'] for r in rows]),num_threads=2)

def corr(a,b):
    if np.ptp(a)==0 or np.ptp(b)==0:return 0.
    return float(np.corrcoef(rankdata(a),rankdata(b))[0,1])

def test_period(model,data,dates):
    ic=[];baseline=[];low=[];all_low=[];picked=[];selected=0
    for day in dates:
        rows=[r for r in data[day] if r['ret'] is not None]
        if len(rows)<10:continue
        s=scores(model,rows)
        y=np.array([r['ret'] for r in rows])
        ic.append(corr(s,y));baseline.append(corr([r['x'][4] for r in rows],y))
        candidates=[i for i,r in enumerate(rows) if r['low']]
        if len(candidates)<3:continue
        order=sorted(candidates,key=lambda i:s[i],reverse=True)
        top=order[:max(1,len(order)//3)]
        low.append(y[top].mean());all_low.append(y[candidates].mean())
        picked.append(float((y[top]>0).mean()));selected+=len(top)
    return ic,baseline,low,all_low,picked,selected

def validate(data,calendar):
    # Four 240-session blocks. No test label is used by its own training fold.
    last=len(calendar)-22
    folds=[];ics=[];baselines=[];subset=[];naive=[];hits=[];selected=0
    for start in range(last-959,last,240):
        if start<300:raise ValueError('short history')
        model,_=train(data,calendar[:start:5],calendar[start])
        test=calendar[start:start+240:20]
        a,b,c,d,h,n=test_period(model,data,test)
        ics+=a;baselines+=b;subset+=c;naive+=d;hits+=h;selected+=n
        folds.append(dict(start=test[0],end=test[-1],n=len(c),excess=round(100*float(np.mean(np.subtract(c,d))),3) if c else None))
    def mean(x):return float(np.mean(x)) if x else 0.
    wins=sum((f['excess'] or 0)>0 for f in folds)
    valid=len(ics)>=40 and mean(ics)>max(0,mean(baselines))
    low_valid=valid and len(subset)>=16 and mean(subset)>max(0,mean(naive)) and wins>=3
    return dict(folds=folds,dates=len(ics),ic=round(mean(ics),4),trendIC=round(mean(baselines),4),
        enabled=valid,reversal=low_valid,lowDates=len(subset),picked=selected,wins=wins,
        selectedMean=round(100*mean(subset),3),baseMean=round(100*mean(naive),3),hit=round(mean(hits)*100,1))

def run():
    with warehouse() as c:
        c.execute('create table if not exists recovery_model(day text,version text,generated text,body text,primary key(day,version))')
        items={k:json.loads(v) for k,v in c.execute('select code,info from fund')}
        asof=items['005658']['day']
        eq={k:f for k,f in items.items() if f['kind'] in ('行业','宽基','风格','股票','混合') and '港股' not in f['name'] and '恒生' not in f['name']}
        old=c.execute('select body from recovery_model where day=? and version=?',(asof,VERSION)).fetchone()
        ready=sorted(k for k,f in eq.items() if f['day']==asof)
        if old and json.loads(old[0])['ready']==ready:return
        history={k:c.execute('select day,change from navs where code=? and day<=? order by day',(k,asof)).fetchall() for k in eq}
    calendar=[d for d,_ in history['005658']]
    data=samples(history,{k:v['group'] for k,v in eq.items()},calendar)
    stats=validate(data,calendar)
    model,n=train(data,calendar[::5],asof)
    rows=[r for r in data[asof] if r['code'] in ready]
    if len(rows)<10:raise ValueError('too few current funds')
    raw=scores(model,rows);ranks=rankdata(-raw,method='min')
    stats.update(train=n,day=asof,count=len(rows))
    subset=[i for i,r in enumerate(rows) if r['low']]
    loworder=sorted(subset,key=lambda i:raw[i],reverse=True)
    fields={r['code']:dict(lowRank=loworder.index(i)+1 if i in subset else None,lowCount=len(subset),rank=int(rank),position=round(r['x'][11]*100,1),draw=round(float(np.expm1(r['x'][8]))*100,2),low=r['low']) for i,(r,rank) in enumerate(zip(rows,ranks))}
    with warehouse() as c:
        c.execute('insert or replace into recovery_model values(?,?,?,?)',(asof,VERSION,stamp(),dump(dict(stats=stats,fields=fields,ready=ready))))
    print(stats)
    audit('rank','ok',stats)
if __name__=='__main__':
    try:run()
    except Exception as exc:
        audit('rank','failed',str(exc)[:200]);raise
