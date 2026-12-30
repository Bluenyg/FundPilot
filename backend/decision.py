"""Goal-aware paper decisions. No order routing or trading credentials."""
from datetime import date,datetime,timedelta
from math import floor,ceil,isfinite
import re
from .engine import money
from .warehouse import Z

from .opportunity import signal
VERSION='target-2.0'
# Shanghai Stock Exchange annual closure notices; weekends remain closed.
CLOSED={
 2026:((101,103),(215,223),(404,406),(501,505),(619,621),(925,927),(1001,1007)),
 2027:((101,103),(205,213),(403,405),(501,505),(609,609),(915,915),(1001,1007))}
def session(d):
    n=d.month*100+d.day
    return d.weekday()<5 and not any(a<=n<=b for a,b in CLOSED.get(d.year,()))
def offset(d,count):
    step=1 if count>0 else -1
    for _ in range(abs(count)):
        d+=timedelta(days=step)
        while not session(d):d+=timedelta(days=step)
    return d
def rate(terms,days):
    bands=terms.get('fees') or []
    # Refuse gaps, overlaps and month/year units; do not extrapolate missing tiers.
    lower=0;chosen=None
    for i,(label,raw) in enumerate(bands):
        match=re.fullmatch(r'(?:大于等于(\d+)天)?[,，]?(?:小于(\d+)天)?',label.replace(' ',''))
        if not match or not raw.endswith('%'):return None
        a,b=match.groups()
        if int(a or 0)!=lower or (not b and (not a or i!=len(bands)-1)):return None
        upper=int(b) if b else float('inf')
        if upper<=lower:return None
        try:v=float(raw[:-1])/100
        except ValueError:return None
        if not 0<=v<1:return None
        if lower<=days<upper:chosen=v
        lower=upper
    return chosen if lower==float('inf') else None

def next_fee_drop(lots,funds,d,last):
    # Isolate the impact of fee tiers at constant NAV, one calendar day per step.
    active=[x for x in lots if x['rate'] and not x['stale']]
    if not active:return None
    for days in range(1,min(31,(last-d).days+1)):
        check=d+timedelta(days=days)
        if not session(check):continue
        saving=0
        for x in active:
            age=(check-date.fromisoformat(x['date'])).days
            r=rate(funds[x['code']]['terms'],age)
            if r is None:return None
            saving+=money(x['value']*x['rate'])-money(x['value']*r)
        if money(saving)>0:return dict(day=str(check),saving=money(saving))
    return None

def number(s,unit):
    m=re.fullmatch(r'(\d+(?:\.\d+)?)'+unit,s or '')
    return float(m[1]) if m else None

def fresh(f,d):
    nav=date.fromisoformat(f['day'])
    return offset(d,-(3 if f['kind']=='海外' else 1))<=nav<=d and 0<=(d-date.fromisoformat(f['updated'][:10])).days<=1

def inspect(f,d,stress):
    t=f['terms'];errors=[]
    if f.get('observations',0)<20:errors.append('有效净值记录不足 20 天')
    if not fresh(f,d):errors.append('净值或交易条款过期')
    if f['kind']=='海外' or '港股' in f['name'] or '恒生' in f['name']:errors.append('跨境交易日和到账周期需单独确认')
    if not f.get('notices'):errors.append('公告列表不完整')
    if t.get('buy')!='开放申购' or t.get('sip')!='支持' or t.get('ceiling')!='无限额':errors.append('申购、定投或限额条件未通过')
    if t.get('sell')!='开放赎回':errors.append('赎回开放状态未通过')
    if t.get('buyConfirm')!='T+1' or t.get('sellConfirm')!='T+1':errors.append('确认周期不是已支持的 T+1')
    if not t.get('zeroEntry'):errors.append('未核实零申购费')
    minimum=number(t.get('sipMin'),'元')
    if minimum is None or minimum<=0:errors.append('定投起点未知')
    early=rate(t,0);normal=rate(t,20)
    if early is None or normal is None:errors.append('赎回费率分档未核实')
    terms_errors=list(errors)
    setup=signal(f)
    ai=f.get('ai') or {}
    q=(ai.get('quantiles') or {}).get('20')
    if not (ai.get('asof')==f['day'] and isinstance(q,list) and len(q)==3 and
            all(type(x) in (int,float) and isfinite(x) and x>=-100 for x in q) and q==sorted(q)):
        errors.append('最新净值缺少有效模型区间');q=None
    elif q[0]<-stress:errors.append(f'20 日模型下沿 {q[0]:.2f}% 低于压力线 −{stress}%')
    elif q[1]<=0:errors.append(f'20 日模型中位数 {q[1]:.2f}%，没有正向信号')
    if q and normal and (1+q[1]/100)*(1-normal)<=1:errors.append('20 日模型中位数不足以覆盖按持有 20 天估算的赎回费')
    if q and normal and q[0]>=-stress and (1+q[0]/100)*(1-normal)<1-stress/100:errors.append('计入赎回费后下行情景超过压力线')
    events=f.get('events') or {}
    if events.get('warning'):errors.append(events['warning'])
    short=(ai.get('quantiles') or {}).get('5')
    if q and isinstance(short,list) and len(short)==3 and all(type(x) in (int,float) and isfinite(x) for x in short) and short[1]<0 and events.get('risks',0)>=2:
        errors.append('近 72 小时有多条风险标题且 5 日模型中位数偏弱，先核实原文')
    if setup['lowZone'] and not setup['confirmed'] and (f['r20']<=0 or f['r5']<=0):
        errors.append('低位回升未通过全部试投条件' if setup['rebound'] else '处在近期低位，回升信号尚不足')
    if not setup['lowZone'] and f['r20']<=0:errors.append(f'近 20 个净值日回报 {f["r20"]:.2f}%，尚未转正')
    if not setup['lowZone'] and f['r5']<=0:errors.append(f'近 5 个净值日回报 {f["r5"]:.2f}%，短期趋势未转正')
    return dict(code=f['code'],errors=errors,trade=terms_errors+([events['warning']] if events.get('warning') else []),fresh=fresh(f,d) and f.get('observations',0)>=20,**setup,low=q[0] if q else None,mid=q[1] if q else None,
        minimum=minimum,early=early,normal=normal,day=f['day'],r5=f['r5'],r20=f['r20'])

def sale_plan(rows,funds,reduce_by,full):
    # Pro-rata across products; FIFO within a product, constrained by minimum residual.
    totals={}
    for row in rows:
        totals.setdefault(row['code'],[]).append(row)
    total=money(sum(x['value'] for x in rows))
    out=[]
    for k,lots in totals.items():
        f=funds[k];t=f['terms']
        held=round(sum(x['qty'] for x in lots),4)
        qty=held if full else min(held,ceil(held*reduce_by/max(.01,total)*100)/100)
        least=number(t.get('minSell'),'份');keep=number(t.get('minKeep'),'份')
        if not full and least is not None and keep is not None:
            qty=min(held,max(least,qty))
            if 0<round(held-qty,4)<keep:qty=held
        left=qty;fee=0;reason=[]
        for lot in lots:
            n=min(left,lot['qty'])
            if not n:break
            if lot['rate'] is None:fee=None
            elif fee is not None:fee+=money(money(n*f['price'])*lot['rate'])
            left=round(left-n,4)
        if t.get('sell')!='开放赎回':reason.append('赎回状态受限或未知')
        if not full and (least is None or keep is None):reason.append('最低份额待核对')
        if fee is None:reason.append('费率待核对')
        if any(x['stale'] for x in lots):reason.append('净值滞后')
        out.append(dict(code=k,quantity=qty,held=held,fee=None if fee is None else money(fee),
                proceeds=None if reason else money(money(qty*f['price'])-fee),warnings=reason))
    return out

def decide(cfg,funds,today,at=None,*,screen=None,scheduled=(),allocated=0,risk=0):
    now=at or datetime.now(Z)
    d=date.fromisoformat(today);due=date.fromisoformat(cfg['due'])
    watch=funds[cfg['code']];step=cfg['stress']/100
    next_open=d if session(d) and (now.hour,now.minute)<(14,45) else offset(d,1)
    last_check=max(next_open,date.fromisoformat(cfg['next']))
    if not session(last_check):last_check=offset(last_check,1)
    held=[];fees=0;uncertain=False;stale=False;holding_guards=[]
    for l in cfg['lots']:
        f=funds[l['code']];age=(d-date.fromisoformat(l['date'])).days
        r=rate(f['terms'],age);value=money(l['qty']*f['price'])
        lag=not fresh(f,d) or f['day']<l['date']
        stale|=lag
        if lag:holding_guards.append(f"{l['code']} 持仓净值待更新")
        if f['terms'].get('sell')!='开放赎回':holding_guards.append(f"{l['code']} 赎回状态需核实")
        if r is None:
            uncertain=True;holding_guards.append(f"{l['code']} 赎回费率待核实")
        else:fees+=money(value*r)
        held.append(dict(**l,value=value,stale=lag,rate=r))
    relevant={x['code'] for x in held}
    if not cfg.get('stopped'):relevant.add(cfg['code'])
    relevant.update(scheduled)
    relevant.update(cfg.get('pending',{}))
    if cfg['pendingCode']:relevant.add(cfg['pendingCode'])
    cross=any(funds[k]['kind']=='海外' or '港股' in funds[k]['name'] or '恒生' in funds[k]['name'] for k in relevant)
    last=offset(due,-(10 if cross else 6))
    value=money(sum(l['value'] for l in held));frozen=cfg['frozen'];transit=cfg['transit']
    exposure=money(value+frozen)
    wealth=money(cfg['cash']+exposure+transit);pnl=money(wealth-cfg['principal'])
    net=None if stale or uncertain else money(pnl-fees)
    breached=cfg['breach'] or (not stale and pnl<0 and pnl<=-cfg['loss'])
    goal=cfg['goal'];gap=money(max(0,goal-(pnl if net is None else net)))
    remaining=money(max(0,cfg['loss']+min(0,pnl)-cfg['buffer']-fees))
    excess=money(max(0,exposure-remaining/step))
    free=max(0,money(cfg['cash']-cfg['reserve']-allocated))
    stress_space=max(0,remaining-exposure*step-risk)
    if screen is None:screen=[inspect(f,d,cfg['stress']) for f in funds.values()]
    focus=next(x for x in screen if x['code']==cfg['code'])
    def capacity(row):
        if row['early'] is None:return 0
        return floor(min(free,stress_space/(step+row['early']))*100+1e-8)/100
    cap=capacity(focus)
    trial=focus['confirmed'] and (focus['r5']<=0 or focus['r20']<=0)
    amount=floor(min(cfg['instalment']*(.25 if trial else 1),cap)*100+1e-8)/100
    guards=list(dict.fromkeys(holding_guards))
    if not (d.year in CLOSED and due.year in CLOSED):guards.append('计划超出已核实的休市日历')
    if offset(last_check,20)>last:guards.append('距离退出预警日不足 20 个交易日，优先保留现金')
    if held and net is not None and net<goal<=pnl:guards.append('账面已达标，但扣除赎回费后仍有差额，先不追加')
    if frozen:guards.append(f'有 {frozen:.2f} 元申购待确认，不重复投入')
    if transit:guards.append(f'有 {transit:.2f} 元赎回款未到账，不新增')
    if cfg['rigid'] or cfg['loss']==0:guards.append('刚性用款或零容亏')
    if cfg['instalment']<=0:guards.append('本期自设金额为零')
    if free<=0:guards.append('没有超过保留现金的余额')
    issues=guards+focus['errors']
    if allocated and (not amount or amount<(focus['minimum'] or 0)):issues.insert(0,f'其他定投已预留 {allocated:.2f} 元，剩余预算不足')
    if not amount and free>0 and cfg['instalment']>0:issues.append('压力预算不足，新增额度为零')
    if focus['minimum'] and amount<focus['minimum']:issues.append(f"可用额度低于 {focus['minimum']:.2f} 元定投起点")
    future='等待新净值、公告和风险条件更新，再重新检查。'
    timed=next_open>=last or d>=last
    full=False;cut=0
    if not held and not frozen and not transit and pnl>=goal:
        action='done';title='目标已兑现，停止新增' if not breached and d<=due else '现金已达目标，核对期限与历史触线'
        future='核对可用现金，保留用款资金。';issues=[f'现金扣除净入金后为 {pnl:.2f} 元。']
    elif timed or breached or (held and (cfg['rigid'] or not cfg['loss'])):
        action='exit' if held else 'settle' if transit or frozen else 'cash'
        if timed:why=f'用款日 {due}，退出预警日 {last}，优先保证到账。'
        elif breached:why='账户已触及亏损线，后续反弹也不自动恢复买入。'
        else:why='当前计划不允许新增风险，先核对已有持仓。'
        title=('用款临近，优先退出' if timed else '停止新增，优先退出') if held else '停止新增，核对在途资金' if transit or frozen else '保留现金，不再投入'
        issues=[why]+holding_guards
        future='核对平台最早可赎回时间和实际到账日，必要退出不等待费率下降。' if held else '检查未完成申请与实际可用余额。'
        full=bool(held)
    elif held and net is not None and net>=goal and not (frozen or transit):
        action='profit';title='预计净收益达标，复核止盈';full=True
        issues=[f'按已披露净值扣除预计退出费后为 {net:.2f} 元，目标 {goal:.2f} 元。']+holding_guards
        future='检查整笔赎回与到账时间。未知价成交可能使最终收益低于目标。'
    elif held and not stale and not uncertain and (excess>=.01 or cfg['cash']<cfg['reserve']):
        action='trim';title='风险或现金不足，复核减仓'
        cut=min(value,max(excess,money(cfg['reserve']-cfg['cash']+fees)))
        issues=[f'压力预算超出对应市值 {excess:.2f} 元，可用现金距保留额还差 {max(0,cfg["reserve"]-cfg["cash"]):.2f} 元。']+holding_guards
        future='按确认份额核对计划，赎回净款到账后再评估剩余风险。'
    elif frozen or transit:
        action='settle';title='先等确认或到账，不重复交易';issues=guards
        future='收到回执后登记实际金额和份额，到账前不复投。'
    elif cfg.get('stopped'):
        action='stopped';title='定投已终止，每日监控继续'
        issues=['不再提示新增定投，仍检查已有持仓、现金和用款期限。']+holding_guards
        future='如需重新定投，选择「恢复定投」并设置复核日。'
    elif issues:
        action='pause';title='本期暂缓定投' if today>=cfg['next'] else '暂不新增，等待条件改善'
    elif last_check>d or now.hour<9:
        action='wait';title='等待定投复核窗口'
        issues=[f'下一复核窗口为 {last_check} 09:00–14:45，需按当天数据重新判断。']
        future='若到时费率、风险与趋势仍符合条件，才考虑本期计划。'
    else:
        action='sip';title='按计划分批投入' if amount>=cfg['instalment'] else '降低本期投入金额'
        issues=[f"近 5 日与 20 日回报均为正，20 日模型下沿为 {focus['low']:.2f}%，未低于压力线。",
                f"已为短持赎回费保留 {money(amount*focus['early']):.2f} 元压力空间。"]
        if trial:
            title='低位小额试投复核'
            issues[0]='5、20、60 日模型中位数同向，低位排序通过验证。本次上限为计划的四分之一。'
        if allocated and amount<cfg['instalment']:issues.append(f'其他定投已预留 {allocated:.2f} 元，本期按剩余预算计算。')
        future='下单前再核对基金代码、定投起点及最新公告。申购后先登记冻结，不追补跳过的金额。'
    if action=='pause' and not guards and focus['errors']:
        future='低位阶段先观察，待回升证据与验证条件齐备，或恢复上涨趋势后，再核对预算和费率。' if focus['lowZone'] else '等趋势、模型风险和交易条件通过后，再复核本期金额。'
    if action=='pause' and holding_guards:title='暂缓新增，先核对持仓'
    elif action=='pause' and any(l['code']==cfg['code'] for l in held):title='继续持有，暂缓新增'
    if (full or cut) and (frozen or transit):issues.append('另有未确认申请或在途款，不能重复卖出或提前复投。')
    sale=sale_plan(held,funds,cut,full) if full or cut else []
    review=amount if action=='sip' else 0
    ranked=[r for r in screen if not r['errors'] and r['minimum']<=cfg['instalment']]
    ranked.sort(key=lambda a:((funds[a['code']].get('events') or {}).get('risks',0),-a['low'],-a['r20'],a['code']))
    basket=[];groups=set()
    for row in ranked:
        group=funds[row['code']].get('group',funds[row['code']]['sector'])
        if group not in groups:
            basket.append(row);groups.add(group)
        if len(basket)>=3:break
    # Alternatives have no buy authority and never alter the saved focus.
    required=None if not (value+review) or net is None else round(100*gap/(value+review),2)
    fee_drop=next_fee_drop(held,funds,d,last) if net is not None and not holding_guards and action in ('wait','pause','sip') else None
    earliest=next_open
    return dict(value=value,wealth=wealth,pnl=pnl,net=net,fees=None if uncertain or stale else money(fees),days=(due-d).days,last=str(last),breach=breached,positions=held,title=title,reasons=list(dict.fromkeys(issues)),cap=0 if cfg.get('stopped') else cap,review=review,excess=excess,stressLoss=money(exposure*step),gap=money(max(0,goal-pnl)),navDays={k:funds[k]['day'] for k in relevant},date=today,
       decision=dict(feeDrop=fee_drop,version=VERSION,action=action,focus=focus,sale=sale,cut=cut,full=full,required=required,netGap=gap if net is not None else None,
          afterStress=money((net if net is not None else pnl)-(exposure+review)*step-review*(focus['early'] or 0)) if net is not None else None,
          nextWindow=None if cfg.get('stopped') else str(last_check),nextScan=str(earliest),future=future,ranked=basket,total=len(screen),passed=len(ranked),
          trigger=str(cfg['next']),checkTime=now.isoformat(timespec='minutes'),remaining=remaining))
