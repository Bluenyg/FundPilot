"""End-of-day signals, dealing on the next observed NAV date. Research assumptions only."""
from datetime import date,timedelta
from bisect import bisect_left,bisect_right
from math import ceil,floor
from statistics import mean
from decimal import Decimal,ROUND_HALF_UP

STRATS={'cash':'保留现金','once':'一次投入','split':'等额分批','trend':'趋势过滤'}
def money(x):return float(Decimal(str(x)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))
def limit(p,pnl=0,value=0,pending=0,cash=None):
    if p['rigid'] or p['loss']==0:return 0
    free=max(0,(p['capital'] if cash is None else cash)-p['reserve'])
    stress=max(0,p['loss']+min(0,pnl)-p['buffer'])*100/p['stress']-value-pending
    return floor(max(0,min(free,stress,p['budget']-value-pending))*100+1e-7)/100
def fifo(lots,n,price,day,short=.015):
    if n<=0 or n>money(sum(x['qty'] for x in lots)):raise ValueError('份额不足')
    fees=cost=gross=0
    while n>0:
        x=lots[0]; q=min(n,x['qty'])
        amount=money(q*price)
        part=money(x['cost']*q/x['qty'])
        fees+=money(amount*(short if (day-x['date']).days<7 else 0))
        gross+=amount;cost+=part
        x.update(qty=money(x['qty']-q),cost=money(x['cost']-part))
        if not x['qty']:lots.pop(0)
        n=money(n-q)
    return money(gross-fees),money(fees),money(cost)

def decision(p,today):
    days=(date.fromisoformat(p['due'])-today).days
    last=date.fromisoformat(p['due'])
    for _ in range(4+p['delay']):
        last-=timedelta(days=1)
        while last.weekday()>4:last-=timedelta(days=1)
    cap=limit(p) if today<last else 0
    reasons=[]
    if days<=0:reasons.append('计划已到期')
    if p['rigid'] or not p['loss']:reasons.append('刚性用款或零容亏')
    if today>=last:reasons.append('已进入预留到账期')
    if cap<1:reasons.append('可投入金额低于模拟起购额')
    if cap and p['goal']>cap*.1:reasons.append('目标需要风险资金贡献超过 10% 的净收益')
    reasons.append('实时费率、限购和开放日尚未核验，暂停新增风险')
    return dict(days=days,cap=cap,required=round(100*p['goal']/cap,2) if cap else None,
                last=str(last),reasons=reasons,action='保留现金',status='DATA_UNVERIFIED',
                available=p['capital'],gap=p['goal'],fees=0,model='未通过前瞻验证',predicted=None)

def replay(p,data,start,strategy,detail=True,accept=1):
    dates,prices,divs=data
    begin=bisect_left(dates,start)
    horizon=(date.fromisoformat(p['due'])-date.fromisoformat(p['created'])).days
    end=start+timedelta(days=horizon)
    if start<dates[0] or end>dates[-1]:raise ValueError('起点或到期日超出快照')
    stop=bisect_right(dates,end)-1
    last=stop-4-p['delay']
    capital=cash=units=p['capital']
    budget=limit(p)
    lots=[];events=[];curve=[];receipts=[];orders=[]
    breach=exiting=added=False
    pending=None
    fees=invested=realized=worst=high=dd=0.
    peak=1.
    def log(kind,amount=0,note='',**kw):
        if detail:events.append(dict(day=str(d),kind=kind,amount=money(amount),cash=money(cash),note=note,**kw))
    d=start
    log('初始入金',cash)
    slots=[] if strategy=='cash' else [start] if strategy=='once' else [start+timedelta(days=horizon*i//3) for i in range(3)]
    tranche=floor(budget*100/max(len(slots),1))/100
    for i in range(begin,stop+1):
        d=dates[i];nav=prices[i]
        for due,amt in receipts[:]:
            if due<=i:
                cash=money(cash+amt);receipts.remove((due,amt));log('赎回到账',amt)
        if pending and pending['confirm']==i:
            o=pending;pending=None
            if o['side']=='申购':
                paid=money(o['amount']*accept)
                cash=money(cash+o['amount']-paid)
                q=money(paid/o['nav'])
                if q:lots.append(dict(date=d,qty=q,cost=paid,nav=o['nav'],code=p['code'],channel='模拟',rate='R1'))
                invested=money(invested+paid)
                o.update(quantity=q,state='确认' if accept==1 else '部分确认' if q else '拒单')
                log('申购'+o['state'],paid,'剩余资金已解冻' if accept<1 else '',quantity=q,nav=o['nav'],order=o['id'])
            else:
                net,fee,cost=fifo(lots,o['quantity'],o['nav'],d,p['fee']/100)
                fees=money(fees+fee);realized=money(realized+net-cost)
                due=o['trade']+3+p['delay']
                receipts.append((due,net))
                o.update(state='已确认',fee=fee,expected=str(dates[due]) if due<len(dates) else None)
                log('赎回确认',net,'转入在途款',fee=fee,nav=o['nav'],quantity=o['quantity'],order=o['id'])
            o['confirmed']=str(d)
        qty=money(sum(x['qty'] for x in lots))
        if divs[i] and qty:
            dividend=money(qty*divs[i]);cash=money(cash+dividend);realized=money(realized+dividend)
            log('现金分红',dividend)
        value=money(qty*nav)
        transit=money(sum(x[1] for x in receipts))
        frozen=pending['amount'] if pending else 0
        wealth=money(cash+value+transit+frozen)
        if p['extra'] and not added and (d-start).days>=p['extraDay']:
            units+=p['extra']/(wealth/units)
            capital=money(capital+p['extra']);cash=money(cash+p['extra']);wealth=money(wealth+p['extra']);added=True
            log('模拟追加到账',p['extra'])
        pnl=money(wealth-capital)
        peak=max(peak,wealth/units);dd=max(dd,1-wealth/units/peak)
        cost=money(sum(x['cost'] for x in lots))
        exitfee=money(sum(money(x['qty']*nav*p['fee']/100) for x in lots if (d-x['date']).days<7))
        liquidation=money(pnl-exitfee)
        high=max(high,liquidation);worst=min(worst,pnl)
        if not breach and pnl<0 and pnl<=-p['loss']:breach=True;log('触及亏损线',pnl)
        if detail:curve.append([str(d),pnl,liquidation,value,transit])
        stopgain=liquidation>=p['goal'] if not p['trail'] else high>=p['goal'] and liquidation<=high-p['goal']*.25
        reason='亏损触线' if breach else '最晚退出' if i>=last else '目标退出' if stopgain else ''
        if reason:exiting=True
        if pending or i>=stop:continue
        if exiting:
            if not qty:continue
            side='赎回';amount=0
        elif slots and d>=slots[0]:
            slots.pop(0)
            if strategy=='trend' and (i<20 or nav<=prices[i-20]):
                log('跳过申购',0,'20 日趋势未转正或样本不足');continue
            amount=min(tranche,limit(p,pnl,value,0,cash),money(budget-invested))
            if amount<1 or i+2>=last or (i and (d-dates[i-1]).days>12):
                log('拒绝申购',0,'额度不足、行情间隔过长或临近用款日');continue
            cash=money(cash-amount);side='申购'
        else:continue
        j=i+1
        pending=dict(id=len(orders)+1,side=side,signal=str(d),trade=j,accepted=str(dates[j]),confirm=j+1,
                     nav=prices[j],amount=amount,quantity=qty if side=='赎回' else 0,state='待确认',fee=0)
        orders.append(pending)
        log(side+'申请',amount,reason or '冻结资金，下一净值日受理',quantity=pending['quantity'],order=pending['id'])
    late=bool(lots or receipts or pending)
    profit=None if late else money(cash-capital)
    labels=(['触线'] if breach else [])+(['逾期'] if late else [])+(['未达标'] if cash-capital<p['goal'] else [])
    if abs(money(cash+value+transit-capital)-pnl)>.01:raise ValueError('对账异常，已冻结')
    out=dict(start=str(start),end=str(end),strategy=strategy,pnl=pnl,liquidation=liquidation,profit=profit,
             fees=fees,invested=invested,worst=worst,breach=breach,late=late,success=not labels,labels=labels,
             gap=money(max(0,p['goal']+capital-cash)),drawdown=round(dd*100,3),cash=cash)
    if detail:
        for o in orders:
            if o.get('expected') and o['expected']<=str(end):o.update(state='已到账',actual=o['expected'])
        out.update(events=events,orders=orders,curve=curve,lots=lots,realized=realized,unrealized=money(value-cost),
                   transit=transit,value=value,capital=capital,exitfee=exitfee,last=str(dates[last+1]) if last>=begin else None)
    return out

def summary(rows):
    n=len(rows)
    if not n:return dict(n=0)
    traded=sum(r['invested']>0 for r in rows)
    wins=sum(r['success'] for r in rows)
    return dict(n=n,wins=wins,traded=traded,positive=sum((r['profit'] or 0)>0 for r in rows),
        conditional=sum(r['success'] and r['invested']>0 for r in rows)/traded if traded else None,
        tail=money(mean(sorted(r['pnl'] for r in rows)[:ceil(.05*n)])),
        breach=sum(x['breach'] for x in rows),late=sum(x['late'] for x in rows),
        avg=money(mean(x['pnl'] for x in rows)),gap=money(mean(x['gap'] for x in rows)))
