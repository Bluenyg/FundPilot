"""Offline rolling monthly comparison, fixed 90-day account. Never imported by the API."""
import numpy as np,json
from pathlib import Path
from datetime import timedelta
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from lightgbm import LGBMClassifier
from backend.market import catalog,history
from backend.engine import replay,summary
P=dict(created='2026-01-01',due='2026-04-01',goal=20,capital=1000,loss=30,stress=10,buffer=0,budget=300,reserve=700,rigid=False,trail=False,fee=1.5,extra=0,delay=0)
strategies=['cash','once','split','trend']
rows=[]
for code,m in catalog().items():
    data=history(m['sha'])
    days,prices,divs=data
    for i,d in enumerate(days):
        if i<61 or d.month==days[i-1].month or d+timedelta(days=90)>days[-1]:continue
        x=np.asarray(prices[i-61:i])
        r=np.diff(np.log(x))
        feats=[x[-1]/x[-n-1]-1 for n in [5,20,60]]+[r.std(),r[-20:].std(),np.minimum(r,0).std(),x[-1]/x.max()-1,x[-1]/x.mean()-1]
        for k,s in enumerate(strategies):
            rec=replay(dict(P,code=code),data,d,s,False)
            rows.append(dict(code=code,month=d.year*12+d.month-1,x=feats+[k==j for j in range(4)],**rec))
rows.sort(key=lambda a:(a['start'],a['code']))
def cut(a,b):
    return [r for r in rows if a<=r['month']<b and date_index(r['end'])<b]
def date_index(s):return int(s[:4])*12+int(s[5:7])-1
def xy(rs):return np.array([r['x'] for r in rs]),np.array([int(r['success']) for r in rs])
def choose(rs,scores):
    return [rs[i+int(np.argmax(scores[i:i+4]))] for i in range(0,len(rs),4)]
def metrics(a):
    s=summary(a)
    return s['wins']/s['n'],-s['breach']/s['n'],s['avg']
def boot(rs,block):
    diffs={}
    for r in rs:diffs.setdefault(r['month'],[]).append(r['delta'])
    x=np.array([np.mean(v) for v in diffs.values()])
    rng=np.random.default_rng(42)
    start=rng.integers(len(x),size=(2000,(len(x)+block-1)//block,1))
    return np.quantile(x[(start+np.arange(block))%len(x)].reshape(2000,-1)[:,:len(x)].mean(axis=1),[.025,.975]).tolist()
out={};oof=[]
for model_name in ['Logistic','LightGBM']:
    picked=[];base=[];folds=[];pairs=[]
    for t in range(rows[0]['month']+48,rows[-1]['month']+1,6):
        train,cal,val,test=cut(t-48,t-12),cut(t-12,t-6),cut(t-6,t),cut(t,t+6)
        if not test or len(set(xy(cal)[1]))<2 or not val:continue
        m=make_pipeline(StandardScaler(),LogisticRegression(max_iter=500)) if model_name=='Logistic' else LGBMClassifier(max_depth=3,num_leaves=6,n_estimators=35,verbosity=-1,n_jobs=1,random_state=42)
        m.fit(*xy(train))
        def raw(q):return m.predict_proba(xy(q)[0])[:,1:2]
        adjust=LogisticRegression().fit(raw(cal),xy(cal)[1])
        ctrl=max(strategies,key=lambda s:metrics([r for r in val if r['strategy']==s]))
        prob=adjust.predict_proba(raw(test))[:,1]
        folds.append(dict(first=test[0]['start'],last=test[-1]['start'],control=ctrl,n=len(train)))
        picks=choose(test,prob)
        ref=[r for r in test if r['strategy']==ctrl]
        picked.extend(picks);base.extend(ref)
        for a,b in zip(picks,ref):pairs.append(dict(month=a['month'],delta=int(a['success'])-int(b['success'])))
        for r,v in zip(test,prob):
            oof.append(dict(model=model_name,start=r['start'],code=r['code'],plan=r['strategy'],p=float(v),y=int(r['success']),freq=float(xy(train)[1].mean())))
    if not pairs:continue
    results=[r for r in oof if r['model']==model_name]
    bins=[]
    for j in range(10):
        z=[r for r in results if int(10*r['p'])==j]
        if z:bins.append([len(z),np.mean([r['p'] for r in z]),np.mean([r['y'] for r in z])])
    out[model_name]=dict(folds=folds,brier=np.mean([(r['p']-r['y'])**2 for r in results]),frequency=np.mean([(r['freq']-r['y'])**2 for r in results]),calibration=bins,model=summary(picked),control=summary(base),ci3=boot(pairs,3),ci6=boot(pairs,6))
Path('research/oof.json').write_text(json.dumps(oof))
Path('research/report.json').write_text(json.dumps(out,indent=2))
print({k:(v['brier'],v['ci3']) for k,v in out.items()})
