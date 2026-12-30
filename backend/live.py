from typing import Literal,Annotated
from datetime import date
from fastapi import APIRouter,Depends,Header,HTTPException
from pydantic import BaseModel,Field,ConfigDict
from .warehouse import warehouse,stamp,dump,migrate
from .portfolio import market,update,evaluate,save_mark
from .store import account
from .decision import inspect
from .outlook import sectors
from .opportunity import rank_candidates
import json,hashlib
router=APIRouter()
User=Annotated[str,Depends(account)]
Currency=Annotated[float,Field(ge=0,le=10000000,allow_inf_nan=False)]
class Entry(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action:Literal['start','edit','opening','deposit','withdraw','freeze','cancel','buy','sell','paid','dividend','skip','undo','stop','resume','delete','add_sip','edit_sip','remove_sip','budget']
    code:str=Field(pattern='^[0-9]{6}$')
    amount:Currency=0
    qty:Currency=0
    date_:date|None=Field(None,alias='date')
    next:date|None=None
    due:date|None=None
    goal:Currency=0
    loss:Currency=0
    reserve:Currency=0
    buffer:Currency=0
    instalment:Currency=0
    stress:int=Field(default=10,ge=5,le=60)
    interval:Literal[7,14,30]=30
    rigid:bool=False
    confirm:Literal['删除']|None=None
    revision:str=Field(default='',max_length=64)

@router.get('/live')
def live(user:User,compact:bool=False,known:str=""):
    with warehouse() as c:
        c.execute('begin')
        funds=market(c)
        news=[]
        for cond in ["code=''","code!=''"]:
            sql = "select * from news where code='' order by published desc limit 100" if cond=="code=''" else "select * from (select *,row_number() over(partition by code order by published desc,seen desc) as seq from news where code!='') where seq<=5 order by published desc"
            news.extend(dict(x) for x in c.execute(sql))
        profile=c.execute('select config,updated from monitors where owner=?',(user,)).fetchone()
        cfg=json.loads(profile[0]) if profile else None
        ts=stamp()
        result=evaluate(cfg,funds,ts[:10]) if cfg else None
        history=[dict(time=r[0],**json.loads(r[1])) for r in c.execute('select stamp,body from briefs where owner=? order by stamp desc limit 120',(user,))]
        for past in history:
            decision=past.pop('decision',None)
            past.pop('positions',None)
            past.pop('thresholds',None)
            rows=past.pop('schedules',[])
            if len(rows)>1:past['plans']=[[row['code'],row['review']] for row in rows]
            if decision:
                past.update(action=decision['action'],cut=decision['cut'],watch=decision['focus']['code'])
        journal=[dict(time=r[0],**json.loads(r[1])['entry']) for r in c.execute('select logged,body from journal where owner=? order by rowid desc limit 100',(user,))]
        jobs=[dict(r) for r in c.execute('select job,time,status from checks where rowid in (select max(rowid) from checks group by job)')]
        stopped={r['code'] for r in result['schedules'] if r['stopped']} if cfg else set()
        checks=[inspect(f,date.fromisoformat(ts[:10]),cfg['stress'] if cfg else 10) for f in funds.values()]
        order=rank_candidates(checks,funds,stopped)
        analysis=dict(order=order,experiment=funds.get('005658',{}).get('experiment'),groups=sectors(checks,funds,stopped),checks={a['code']:a for a in checks})
        if c.execute("select 1 from sqlite_master where type='table' and name='forward_checks'").fetchone():
            analysis['forward']=[dict(x) for x in c.execute('select signal,count(*) n,count(gross) completed,round(avg(gross),2) mean from forward_checks group by signal')]
        result=dict(analysis=analysis,config=cfg,mark=result,history=history,journal=journal,revision=profile[1] if profile else '',asof=ts,jobs=jobs)
        if compact:
            # Only public quote and news fields participate in this version.
            version=hashlib.sha256(dump([funds,news]).encode()).hexdigest()[:24]
            result['version']=version
            if version==known:return result
            for item in funds.values():
                item.pop('hash',None)
                item['terms'].pop('hash',None)
                item['line']=[round(x,2) for x in item['line']]
            for rec in news:rec.pop('seq',None)
        return dict(**result,funds=funds,news=news)

@router.post('/live/update')
def update_and_read(item:Entry,user:User,key:Annotated[str,Header(alias='Idempotency-Key',min_length=8,max_length=100)],known:str=""):
    entry(item,user,key)
    return live(user,compact=True,known=known)

@router.post('/live')
def entry(item:Entry,user:User,key:Annotated[str,Header(alias='Idempotency-Key',min_length=8,max_length=100)]):
    r=item.model_dump(mode='json',by_alias=True)
    if r['confirm'] is None:r.pop('confirm')
    if any(round(r[k],2)!=r[k] for k in ('amount','reserve','goal','loss','instalment','buffer')) or round(item.qty,4)!=item.qty:
        raise HTTPException(422,'金额最多两位小数，份额最多四位小数')
    with warehouse() as c:
        c.execute('begin immediate')
        exist=c.execute('select body from journal where owner=? and key=?',(user,key)).fetchone()
        if exist:
            if json.loads(exist[0])['entry']!=r:raise HTTPException(409,'重复键冲突')
            return {'ok':True}
        prev=c.execute('select config,updated from monitors where owner=?',(user,)).fetchone()
        if (prev[1] if prev else '')!=item.revision:raise HTTPException(409,'账户已更新，请刷新后重新核对')
        cfg=json.loads(prev[0]) if prev else None
        if item.action=='delete':
            if not cfg or item.code!=cfg['code'] or item.confirm!='删除':
                raise HTTPException(422,'请核对计划并输入「删除」')
            # The revision check and owner-scoped erasure share the writer lock with mark_all.
            c.execute('delete from briefs where owner=?',(user,))
            c.execute('delete from journal where owner=?',(user,))
            c.execute('delete from monitors where owner=?',(user,))
            return {'ok':True}
        funds=market(c)
        if item.code not in funds:raise HTTPException(422,'暂未收录此基金')
        try:
            if item.action=='undo':
                last=c.execute('select body from journal where owner=? order by rowid desc limit 1',(user,)).fetchone()
                if not last or json.loads(last[0])['entry']['action'] in ('start','undo'):raise ValueError('当前无可撤销的回执')
                cfg=json.loads(last[0])['before']
            else:cfg=update(cfg,r,stamp()[:10])
            save_mark(c,user,cfg,funds)
            c.execute('insert into journal values(?,?,?,?)',(user,key,stamp(),dump(dict(entry=r,before=json.loads(prev[0]) if prev else None))))
        except ValueError as e:raise HTTPException(422,str(e))
    return {'ok':True}
