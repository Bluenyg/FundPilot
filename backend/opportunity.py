"""Observation signals independent of purchase permissions and account size."""
from math import isfinite
import json
from datetime import timedelta

def horizon(f,n):
    model=f.get('ai') or {}
    q=(model.get('quantiles') or {}).get(str(n))
    if (model.get('asof')==f.get('day') and isinstance(q,list) and len(q)==3
        and all(type(x) in (int,float) and isfinite(x) and x>=-100 for x in q) and q==sorted(q)):
        return q

def attach_predictions(c,funds,now,records):
    tables={r[0] for r in c.execute("select name from sqlite_master where type='table'")}
    if 'news_tone' in tables:
        tones={r[0]:json.loads(r[1]) for r in c.execute("""select t.url,t.body from news_tone t join news n on n.url=t.url and n.headline=t.headline
            where t.generated<=? and n.published>=?""",(now.isoformat(),(now-timedelta(days=3)).date().isoformat()))}
        for a in records:
            if not a['code'] and a['url'] in tones:a['tone']=tones[a['url']]
    if 'recovery_model' in tables and '005658' in funds:
        model=c.execute("select body from recovery_model where day=? and version='recovery-2' and generated<=?",(funds['005658']['day'],now.isoformat())).fetchone()
        if model:
            body=json.loads(model[0]);stats=body['stats']
            for k,row in body['fields'].items():
                if k in funds and funds[k]['day']==stats['day']:
                    funds[k]['recovery']=dict(**row,count=stats['count'],enabled=stats['enabled'],reversal=stats['reversal'])
            funds['005658']['experiment']=stats

def signal(f):
    curve=f.get('line',[])[-60:]
    q5,q20,q60=[horizon(f,t) for t in (5,20,60)]
    position=draw=None
    if len(curve)==60 and min(curve)>0:
        lo,hi=min(curve),max(curve)
        position=round(100*(curve[-1]-lo)/(hi-lo),1) if hi>lo else None
        draw=round(100*(curve[-1]/hi-1),2)
    rec=f.get('recovery') or {}
    low=bool(rec.get('low',position is not None and position<=35 and draw<=-3))
    if rec:position,draw=rec['position'],rec['draw']
    short=q5[1] if q5 else None
    long=q60[1] if q60 else None
    positive=bool(q20 and q20[1]>0)
    recovery=bool(low and positive and (q5 and short>0 or q60 and long>0))
    confirmed=bool(recovery and q5 and q60 and short>0 and long>0 and rec.get('reversal') and rec.get('enabled')
                   and rec.get('lowCount',0)>=3 and rec.get('lowRank') and rec['lowRank']<=rec['lowCount']//3)
    # Weak or missing long-horizon evidence stays in observation.
    if not q20:phase='等待更新'
    elif recovery:phase='低位回升观察'
    elif low:phase='低位待确认'
    elif positive and f['r20']>0 and f['r5']>0:phase='趋势延续'
    elif positive:phase='方向转暖'
    else:phase='方向偏弱'
    return dict(phase=phase,position=position,draw=draw,lowZone=low,rebound=recovery,
                confirmed=confirmed,short=short,long=long)

def rank_candidates(checks,funds,stopped):
    # Borda rank fusion across common horizons. No return is imputed for missing models.
    pool=[]
    for r in checks:
        k=r['code'];f=funds[k]
        if k in stopped or not r.get('fresh') or r.get('mid') is None:continue
        q=[horizon(f,n) for n in (5,20,60)]
        if not all(q):continue
        values=[v[1]/max(.25,v[1]-v[0]) for v in q]
        rec=f.get('recovery') or {}
        if rec.get('enabled'):values.append((rec['count']-rec['rank'])/max(1,rec['count']-1))
        pool.append((k,values))
    def pct(col,value):
        dist=[v[col] for _,v in pool]
        return (sum(x<value for x in dist)+.5*sum(x==value for x in dist))/len(dist)
    ranked=[]
    for k,values in pool:
        evidence=[pct(i,v) for i,v in enumerate(values[:3])]
        if len(values)==4:evidence.append(values[3])
        f=funds[k];events=f.get('events') or {}
        # Negative news gets precedence only as a caution/tie break.
        ranked.append((k,round(100*sum(evidence)/len(evidence),1),events.get('risks',0),events.get('netTone',0)))
    ranked.sort(key=lambda x:(-x[1],x[2],-x[3],x[0]))
    idx={r['code']:r for r in checks}
    for i,(k,score,_,_) in enumerate(ranked,1):
        idx[k].update(place=i,score=score)
    return [r[0] for r in ranked]
