"""Multiple fund schedules share one account, cash ledger and risk limit."""
from datetime import date,timedelta,datetime
from .warehouse import Z
from .decision import decide,inspect
from .engine import money
from .outlook import thresholds

def schedules(cfg):
    # The first row stays in the original location so existing accounts need no migration.
    return [cfg,*cfg.get('additional',[])]

def find(cfg,code):
    return next((row for row in schedules(cfg) if row['code']==code),None)

def advance(row,day):
    row['next']=str(date.fromisoformat(day)+timedelta(days=row['interval']))

def change(cfg,r,day):
    code=r['code'];kind=r['action'];row=find(cfg,code)
    if kind=='add_sip':
        if row:raise ValueError('该基金已有定投，请修改现有设置')
        row=dict(code=code,stopped=False)
        cfg.setdefault('additional',[]).append(row)
    if not row:raise ValueError('定投已移除，请刷新')
    if kind in ('add_sip','edit_sip'):
        if not (r['instalment']>0 and r.get('next') and day<=r['next']<=cfg['due'] and day<cfg['due']):
            raise ValueError('请核对每期金额、复核日与账户用款日')
        row.update({k:r[k] for k in ('next','interval','instalment')})
    elif kind=='remove_sip':
        others=cfg.get('additional',[])
        if not others or r.get('confirm')!='删除':raise ValueError('请确认移除，最后一只可选择终止定投')
        if row is cfg:cfg.update(others.pop(0))
        else:others.remove(row)
    elif kind=='stop':
        if row.get('stopped'):raise ValueError('已终止定投')
        row['stopped']=True
    elif kind=='resume':
        if not row.get('stopped'):raise ValueError('定投尚未终止')
        if row['instalment']<=0:raise ValueError('请先设置每期金额')
        if not r.get('next') or not day<=r['next']<=cfg['due'] or day>=cfg['due']:raise ValueError('请核对复核日和用款日')
        row.update(stopped=False,next=r['next'])
    elif kind=='skip':
        if row.get('stopped') or day<row['next']:raise ValueError('未到复核日或定投已终止')
        advance(row,day)
    return cfg

def evaluate(cfg,funds,today,at=None):
    rows=schedules(cfg)
    now=at or datetime.now(Z)
    d=date.fromisoformat(today)
    screen=[inspect(f,d,cfg['stress']) for f in funds.values()]
    codes=[row['code'] for row in rows]
    active=[row['code'] for row in rows if not row.get('stopped')]
    # A stable earliest-due order, then creation order. Reserve cash and stress
    # space only for positive reviews, never mutate recorded balances.
    allocated=risk=fees=0
    results={}
    for row in sorted(rows,key=lambda r:r['next']):
        code=row['code']
        working=dict(cfg,code=code,instalment=row['instalment'],interval=row['interval'],next=row['next'],stopped=row.get('stopped',False))
        mark=decide(working,funds,today,now,screen=screen,scheduled=active,allocated=allocated,risk=risk)
        detail=mark['decision']
        amount=mark['review']
        if amount:
            early=detail['focus']['early']
            allocated=money(allocated+amount)
            risk+=amount*(cfg['stress']/100+early)
            fees+=amount*early
        results[code]=mark
    chosen=next((k for k,v in results.items() if v['review']),next((k for k in results if not find(cfg,k).get('stopped')),codes[0]))
    main=results[chosen]
    decision=main['decision']
    summaries=[]
    for row in rows:
        code=row['code'];m=results[code];detail=m['decision']
        summaries.append(dict(code=code,interval=row['interval'],instalment=row['instalment'],next=row['next'],stopped=row.get('stopped',False),
            review=m['review'],action=detail['action'],title=m['title'],reasons=m['reasons'],window=detail['nextWindow'],
            value=money(sum(l['value'] for l in m['positions'] if l['code']==code))))
    main['schedules']=summaries
    if len(active)>1 and not allocated and decision['action'] in ('pause','wait'):
        main.update(title='今天暂不新增定投',reasons=['各只基金的复核时间和未通过的条件见上方「我的定投」。'])
        decision.update(future='点击各基金的状态查看原因，到达复核窗口后按最新数据重新判断。')
    if len(active)>1 and allocated:
        main.update(review=allocated,title='今日可复核定投合计',reasons=[f"{s['code']} · 本期可复核 {s['review']:.2f} 元" for s in summaries if s['review']])
        decision.update(newFees=money(fees),afterStress=money(main['net']-(main['value']+cfg['frozen'])*cfg['stress']/100-risk),
            required=round(100*decision['netGap']/(main['value']+allocated),2))
    archived=set(codes)-set(active)
    decision['ranked']=[x for x in decision['ranked'] if x['code'] not in archived]
    main['thresholds']=thresholds(main,cfg,funds)
    return main
