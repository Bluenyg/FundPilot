"""Manual confirmations and daily marks. Never place broker orders."""
import json,math
from .schedules import evaluate, find, advance, change
from datetime import date,timedelta,datetime
from .warehouse import Z,dump,stamp,warehouse
from .engine import money
from .outlook import enrich

def market(c):
    out={}
    for rec in c.execute('select code,info from fund order by code'):
        k=rec['code'];x=json.loads(rec['info'])
        prices=c.execute('select day,change from navs where code=? order by day desc limit 61',(k,)).fetchall()[::-1]
        def ret(n):return round(100*(math.prod(1+r[1]/100 for r in prices[-n:])-1),2)
        line=[100.]
        for row in prices[1:]:line.append(round(line[-1]*(1+row[1]/100),4))
        x.update(observations=len(prices),r5=ret(5),r20=ret(20),r60=ret(60),line=line,draw=round(100*(line[-1]/max(line)-1),2),ai=None)
        r=c.execute('select body,generated from inference where code=? and day=? order by generated desc limit 1',(k,x['day'])).fetchone()
        if r:
            m=json.loads(r[0]);raw=m.pop('raw',{})
            votes=[v[0]>v[1] for key,v in raw.items() if key.endswith('risk')]
            m.update(generated=r[1],signal='触线模型不可用' if not votes else '分批触线分数较低' if all(votes) else '一次投入触线分数较低' if not any(votes) else '触线模型分歧')
            x['ai']=m
        out[k]=x
    enrich(c,out)
    return out
def require(ok,msg):
    if not ok:raise ValueError(msg)
def update(cfg,r,day):
    kind=r['action'];code=r['code'];amt=r['amount'];q=r['qty']
    if kind in ('start','edit','budget'):
        require((kind=='start')==(cfg is None),'账户状态已变化，请刷新')
        if cfg:require(cfg['code']==code,'请通过新增定投添加基金，原计划不会被替换')
        if not cfg:
            require(amt>=1,'初始本金至少 1 元')
            cfg=dict(cash=amt,principal=amt,lots=[],frozen=0,transit=0,pendingCode='',breach=False,created=day)
        require(r['due'] and r['due']>day and r['goal']>0 and max(r['reserve'],r['loss'])<=max(0,cfg['principal']),'请检查用款日、目标及预算')
        if kind=='budget':
            cfg.update({k:r[k] for k in ('due','goal','loss','stress','reserve','rigid','buffer')})
            return cfg
        cfg.update({k:r[k] for k in ('due','code','goal','loss','stress','reserve','interval','instalment','rigid','buffer')})
        cfg['next']=r['next'] or day
        require(day<=cfg['next']<=cfg['due'],'请在今天与用款日之间选择复核日')
        return cfg
    require(cfg is not None,'请先建立监控')
    require(cfg['created']<=day and (not r.get('date') or r['date']<=day),'不能提前登记回执')
    cash=cfg['cash']
    if kind in ('stop','resume','skip','add_sip','edit_sip','remove_sip'):
        return change(cfg,r,day)
    pending=cfg.setdefault('pending',{cfg['pendingCode']:cfg['frozen']} if cfg['frozen'] else {})
    proceeds=cfg.setdefault('proceeds',{'legacy':cfg['transit']} if cfg['transit'] else {})
    if kind=='cancel':
        require(code in pending,'这只基金没有冻结中的申请')
        cash+=pending.pop(code)
    else:require(amt>0,'请填写实际金额')
    if kind in ('deposit','withdraw','dividend'):
        signed=-amt if kind=='withdraw' else amt
        cash+=signed
        if kind!='dividend':cfg['principal']=money(cfg['principal']+signed)
    if kind=='freeze':
        require(code not in pending,'请先处理这只基金的未确认申请')
        pending[code]=amt;cash-=amt
    if kind in ('buy','opening'):
        require(q>0 and r['date'],'请填写确认日期及份额')
        if kind=='opening':require(r['date']<=cfg['created'],'已有持仓应早于或等于建账日')
        if code in pending and kind=='buy':
            require(amt<=pending[code],'超过该基金冻结金额')
            cash+=pending.pop(code)
        cash-=amt
        cfg['lots'].append(dict(code=code,cost=amt,qty=q,date=r['date']))
        cfg['lots'].sort(key=lambda a:a['date'])
        row=find(cfg,code)
        if kind=='buy' and row and not row.get('stopped') and day>=row['next']:advance(row,day)
    if kind=='sell':
        require(q>0 and r['date'],'请填写赎回确认日期与份额')
        for lot in cfg['lots']:
            if lot['code']!=code or lot['date']>r['date'] or q<=0:continue
            n=min(lot['qty'],q)
            lot['cost']=money(lot['cost']*(1-n/lot['qty']))
            lot['qty']=round(lot['qty']-n,4);q=round(q-n,4)
        require(q==0,'确认日期当日的可赎回份额不足')
        cfg['lots']=[x for x in cfg['lots'] if x['qty']]
        proceeds[code]=money(proceeds.get(code,0)+amt)
    if kind=='paid':
        require(amt<=money(proceeds.get(code,0)+proceeds.get('legacy',0)),'到账额超过该基金在途款')
        left=amt
        for k in (code,'legacy'):
            if k in proceeds and left>0:
                n=min(left,proceeds[k]);left=money(left-n)
                proceeds[k]=money(proceeds[k]-n)
                if not proceeds[k]:del proceeds[k]
        cash+=amt
    cfg.update(frozen=money(sum(pending.values())),pendingCode=next(iter(pending),''),transit=money(sum(proceeds.values())))
    require(money(cash)>=0 and abs(cfg['principal'])<=100000000,'请核对可用现金和累计净入金')
    cfg['cash']=money(cash)
    return cfg

def save_mark(c,owner,cfg,funds):
    ts=datetime.now(Z).isoformat(timespec='microseconds')
    result=evaluate(cfg,funds,ts[:10]);cfg['breach']=result['breach']
    c.execute('insert or replace into monitors values(?,?,?)',(owner,dump(cfg),ts))
    c.execute('insert into briefs values(?,?,?,?)',(owner,ts[:10],ts,dump(result)))
    return result
def mark_all():
    with warehouse() as c:
        c.execute('begin immediate')
        funds=market(c)
        for row in c.execute('select owner,config from monitors').fetchall():
            save_mark(c,row[0],json.loads(row[1]),funds)
if __name__=='__main__':mark_all()
