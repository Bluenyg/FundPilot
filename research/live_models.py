"""Offline-only numerical inference on disclosed percentage changes. No user data."""
import os,hashlib,traceback
os.environ.update(HF_HUB_OFFLINE='1',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',TOKENIZERS_PARALLELISM='false')
import json,numpy as np,torch
from pathlib import Path
from backend.warehouse import warehouse,stamp,audit,dump
from backend.engine import replay
from datetime import date,timedelta
from chronos import Chronos3Pipeline
from tabicl import TabICLClassifier
from lightgbm import LGBMClassifier
torch.manual_seed(42)
torch.set_num_threads(4)
version='pilot-2.2'
def check(file,sha):
    with open(file,'rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==sha
def feat(r):
    path=np.exp(np.cumsum(r[-60:]))
    return [r[-n:].sum() for n in (5,20,60)]+[r[-20:].std(),r[-60:].std(),np.minimum(0,r[-60:]).std(),path[-1]/path.max()-1,path[-1]/path.mean()-1]
def sample(code,rs):
    dates=[date.fromisoformat(row[0]) for row in rs]
    r=np.log1p(np.array([row[1] for row in rs])/100)
    assert np.isfinite(r).all()
    adj=np.exp(np.cumsum(r))*1.0
    p=dict(created='2026-01-01',due='2026-04-01',capital=1000,goal=20,loss=30,budget=300,reserve=700,buffer=0,stress=10,rigid=False,delay=0,extra=0,trail=False,fee=1.5,code=code)
    train=[]
    for i in range(65,len(dates),22):
        if dates[i]+timedelta(days=90)>=dates[-1]:break
        for k,s in enumerate(['once','split']):
            a=replay(p,(dates,adj,[0]*len(r)),dates[i],s,False)
            train.append((dates[i],dates[i]+timedelta(days=90),feat(r[:i])+[k],int(a['success']),int(a['breach'])))
    return r,train
def run():
    check('models/tabicl.ckpt','bdc7dbd5e4ff21f8f0456fcf90c6b7cdf72dbea960f2d05b19bec19f9b3d4ed0')
    check('models/chronos/model.safetensors','ff8ec0605f8fa6114fa8b9a379a016babb547c7dada91c007ac9bea7643a8ccc')
    with warehouse() as c:
        pending=c.execute('select code,json_extract(info,"$.day") from fund where not exists(select 1 from inference i where i.code=fund.code and i.day=json_extract(info,"$.day") and version=?)',(version,)).fetchall()
        if not pending:return
        histories={code:c.execute('select day,change from navs where code=? order by day',(code,)).fetchall() for code,day in pending}
        for row in c.execute('select code from fund').fetchall():
            if row[0] not in histories:histories[row[0]]=c.execute('select day,change from navs where code=? order by day',(row[0],)).fetchall()
    ts=min(date.fromisoformat(d) for k,d in pending)
    train=[];series={};infer={}
    for code,rs in histories.items():
        r,labels=sample(code,rs)
        series[code]=r
        train+=labels
    train=[x for x in train if x[1]<ts]
    test=[feat(series[k])+[j] for k,d in pending for j in (0,1)]
    split=ts-timedelta(days=400)
    fit=[x for x in train if x[1]<split]
    if len(fit)>3800:
        fit=[fit[i] for i in sorted(np.random.default_rng(42).choice(len(fit),3800,replace=False))]
    val=[x for x in train if x[0]>=split]
    print('Training/evaluation',len(fit),len(val),flush=True)
    results={};stats={}
    for col,target in [(3,'goal'),(4,'risk')]:
        X=np.array([x[2] for x in fit]);y=np.array([x[col] for x in fit])
        truth=np.array([x[col] for x in val])
        xval=np.array([x[2] for x in val]+test)
        for name,clf in [('LightGBM',LGBMClassifier(n_estimators=50,num_leaves=7,max_depth=3,n_jobs=3,verbosity=-1,random_state=42)),('TabICLv2',TabICLClassifier(model_path='models/tabicl.ckpt',allow_auto_download=False,n_estimators=2,device='cpu',n_jobs=2,random_state=42))]:
            print(target,name,flush=True)
            clf.fit(X,y)
            prob=clf.predict_proba(xval)[:,1]
            assert np.isfinite(prob).all()
            results[name+target]=prob[len(val):]
            stats[name+target]=dict(brier=round(float(np.mean((prob[:len(val)]-truth)**2)),5),base=round(float(np.mean((y.mean()-truth)**2)),5))
    print('Chronos-3 Base',flush=True)
    model=Chronos3Pipeline.from_pretrained('models/chronos',device_map='cpu',dtype=torch.float32)
    for n in [5,20,60]:
        batch=np.stack([series[k][-256:] for k,d in pending]).astype('float32')
        q,_=model.predict_quantiles(torch.from_numpy(batch[:,None,:]),prediction_length=n,quantile_levels=[.1,.5,.9],aggregation='sum')
        vals=np.array([a.detach().cpu().numpy().reshape(-1) for a in q])
        assert vals.shape==(len(pending),3) and np.isfinite(vals).all()
        infer[n]=np.round(np.expm1(vals.astype(float))*100,2)
        print(n,infer[n][0],flush=True)
    with warehouse() as c:
        for i,(code,d) in enumerate(pending):
            fields={k:v[2*i:2*i+2].tolist() for k,v in results.items()}
            body=dict(quantiles={n:a[i].tolist() for n,a in infer.items()},raw=fields,stats=stats,n=len(fit),validation=len(val),cut=str(split),asof=d,version=version)
            c.execute('insert or ignore into inference values(?,?,?,?,?)',(code,d,version,stamp(),dump(body)))
    audit('AI','ok',dict(n=len(pending),stats=stats))
if __name__=='__main__':
    try:run()
    except Exception as ex:
        audit('AI','failed',str(ex)[:400]);raise
