"""Point-in-time news matching, group breadth and per-fund exit arithmetic."""
from datetime import datetime,timedelta
from statistics import median
from collections import defaultdict
from math import ceil
import json,re
from .warehouse import Z
from .engine import money
from .opportunity import attach_predictions

WORDS={
'芯片':'半导体|晶圆|存储芯片','电子':'消费电子|电子元件','通信5G':'通信设备|5G|光模块','软件':'软件行业|软件服务','计算机':'算力|服务器','人工智能':'大模型|人工智能|AI算力|AI应用','科技成长':'科技股','可选消费':'消费品','消费龙头':'消费品|促消费','农业':'农产品|粮食','畜牧养殖':'养殖|生猪','食品饮料':'食品行业|饮料','医疗':'医保|医疗服务','中证医疗':'医疗服务|医保','医药':'药企|药品','创新药':'新药|药品审批','证券保险':'证券业|保险业|险企','券商':'证券公司|券商股|券商业绩|券商板块|券商行业','银行':'银行业|银行股|商业银行','房地产':'楼市|房地产|商品房','新能源车':'新能源汽车|电动汽车|新能源车','汽车':'汽车消费|车企|汽车行业','军工':'国防军工','航空航天':'卫星|商业航天','电池':'锂电|固态电池','光伏':'光伏|太阳能','电力':'电网|电价','有色金属':'铜价|铝价','黄金股':'黄金|金价','黄金':'金价|黄金','短债':'短债|债市','政策性金融债':'国开债|政策性金融债','纳斯达克100':'纳斯达克|纳指','标普500':'标普500','恒生科技':'恒生科技|恒科指','创业板50':'创业板','港股通':'港股通|南向资金','中证红利':'红利指数|红利股','红利低波':'红利指数|红利股','港股红利':'港股红利','日经225':'日经指数|日经225'}
NEG=re.compile('大跌|重挫|下调评级|暴跌|预亏|下滑|断供|收紧|制裁|大幅下降|停产|风险提示|订单减少|出口管制|立案调查')
POS=re.compile('上调评级|超预期|增长|回暖|扩产|突破|补贴|支持政策|增持|上调预期|订单增加')
BLOCK=re.compile('暂停.{0,15}(?:申购|定投|赎回)|清算报告|终止基金合同|暂停办理基金份额')
RECOVER=re.compile('恢复.{0,15}(?:申购|定投|赎回)')
def instant(s):
    try:t=datetime.fromisoformat(s)
    except (TypeError,ValueError):return None
    return t.astimezone(Z) if t.tzinfo else t.replace(tzinfo=Z)

def match_news(f,records,now):
    topic=f['sector']
    keys=WORDS.get(topic,topic).split('|')
    if topic not in ('电子','银行','汽车','软件','券商'):keys.append(topic)
    events=[];unique=set();warning=None;reopened=False
    for a in records:
        code=a['code'];title=a['headline']
        if code and code!=f['code']:continue
        if not code and not any(k in title for k in keys):continue
        t=instant(a['published']);observed=instant(a['seen'])
        if not t or not observed or t>now or observed>now or now-t>timedelta(days=7 if code else 3):continue
        if not a['url'].startswith('https://'):continue
        key=re.sub(r'\W','',title)
        if key in unique:continue
        unique.add(key)
        if code:
            if RECOVER.search(title):reopened=True
            if reopened or not BLOCK.search(title):continue
            warning='近期基金公告涉及申赎或合同状态，核实生效日期后再评估'
            tag='交易公告'
        else:
            neg=bool(NEG.search(title));pos=bool(POS.search(title))
            tag='风险线索' if neg and not pos else '积极线索' if pos and not neg else '相关报道'
        tone=a.get('tone') if not code else None
        if tone and tone['margin']<-.5 and tag=='相关报道':tag='风险线索'
        events.append(dict(tone=tone,tag=tag,headline=title,url=a['url'],source=a['source'],published=a['published']))
    events.sort(key=lambda a:('交易公告','风险线索','积极线索','相关报道').index(a['tag']))
    risks=sum(e['tag']=='风险线索' for e in events)
    tones=[e['tone']['margin'] for e in events if e['tone']]
    return dict(netTone=round(sum(tones)/len(tones),3) if tones else 0,analyzed=len(tones),items=events[:3],risks=risks,total=len(events),warning=warning)

def enrich(c,funds):
    now=datetime.now(Z)
    records=[dict(a) for a in c.execute('select * from news where published>=? order by published desc,seen desc',((now-timedelta(days=7)).date().isoformat(),))]
    attach_predictions(c,funds,now,records)
    has_model=c.execute("select 1 from sqlite_master where type='table' and name='sector_model'").fetchone()
    scores={}
    if has_model:
        scores={k:json.loads(body) for k,body in c.execute("select s.code,s.body from sector_model s join fund f on f.code=s.code and s.day=json_extract(f.info,'$.day') where s.version='peer-logit-1'")}
    indexed=defaultdict(list)
    for a in records:indexed[a['code']].append(a)
    for k,f in funds.items():
        f['events']=match_news(f,indexed[k]+indexed[''],now)
        f['peer']=scores.get(k)

def sectors(screen,funds,stopped):
    groups=defaultdict(list)
    for r in screen:
        f=funds[r['code']]
        if r['mid'] is None or f.get('observations',0)<20 or '净值或交易条款过期' in r['errors']:continue
        groups[f.get('group') or f['sector']].append(r)
    out=[]
    for group,rows in groups.items():
        latest=max(r['day'] for r in rows)
        rows=[r for r in rows if r['day']==latest]
        n=len(rows)
        up=sum(r['r20']>0 for r in rows)
        short=median(r['r5'] for r in rows);long=median(r['r20'] for r in rows)
        mid=median(r['mid'] for r in rows)
        lows=[r for r in rows if r.get('lowZone')]
        recovering=[r for r in lows if r.get('rebound')]
        if n<2:phase='样本不足'
        elif short>0 and long>0 and up/n>=.6 and mid>0:phase='趋势延续'
        elif len(recovering)>=2 and len(recovering)*3>=n:phase='低位分化回升'
        elif short>0 and long<=0:phase='短期回暖'
        elif short<=0 and long<=0:phase='仍在走弱'
        else:phase='信号分化'
        eligible=[r for r in rows if not r['errors'] and r['code'] not in stopped]
        def rank(r):
            f=funds[r['code']];peer=f.get('peer') or {}
            return (-(f.get('events') or {}).get('risks',0),r['low'],peer['score'] if peer.get('enabled') else .5,r['r20'])
        representative=max(eligible,key=rank)['code'] if eligible else None
        visible=sorted([r for r in rows if r['code'] not in stopped and r.get('place')],key=lambda a:a['place'])
        watch=next((r['code'] for r in visible if r.get('rebound')),visible[0]['code'] if visible else None)
        related=[i for r in rows for i in (funds[r['code']].get('events') or {}).get('items',[]) if i['tag']!='交易公告']
        related.sort(key=lambda i:(i['tag']=='风险线索',i['published']),reverse=True)
        out.append(dict(watch=watch,lows=len(lows),recovering=len(recovering),group=group,phase=phase,up=up,n=n,r5=round(short,2),r20=round(long,2),mid=round(mid,2),day=latest,
            representative=representative,event=related[0] if related else None,codes=[r['code'] for r in rows]))
    return sorted(out,key=lambda a:(['低位分化回升','趋势延续','短期回暖','信号分化','仍在走弱','样本不足'].index(a['phase']),-a['up']/a['n'],-a['r20']))

def thresholds(mark,cfg,funds):
    # Solve for a single NAV with all other values, quantities and fee bands fixed.
    grouped=defaultdict(list)
    for lot in mark['positions']:grouped[lot['code']].append(lot)
    out={}
    for code,lots in grouped.items():
        f=funds[code]
        if any(x['stale'] or x['rate'] is None for x in lots) or f['terms'].get('sell')!='开放赎回':continue
        units=sum(l['qty']*(1-l['rate']) for l in lots)
        if not units:continue
        cost=money(sum(x['cost'] for x in lots))
        proceeds=money(sum(x['value']-money(x['value']*x['rate']) for x in lots))
        gap=mark['decision']['netGap']
        target=None if gap is None or cfg['frozen'] or cfg['transit'] or mark['breach'] else ceil((proceeds+gap)/units*10000-1e-7)/10000
        out[code]=dict(cost=cost,gain=money(proceeds-cost),breakEven=ceil(cost/units*10000-1e-7)/10000,target=target)
    return out
