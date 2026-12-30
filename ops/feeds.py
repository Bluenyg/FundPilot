"""Collect disclosed NAV, published fund terms, market headlines and product notices."""
import re,json,html,sys,requests,hashlib,gzip
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from backend.warehouse import warehouse,dump,migrate,audit,stamp,Z
UNIVERSE={
 "005658": [
  "宽基",
  "沪深300",
  "大盘与小盘"
 ],
 "006382": [
  "宽基",
  "中证500",
  "大盘与小盘"
 ],
 "006487": [
  "宽基",
  "中证1000",
  "大盘与小盘"
 ],
 "019871": [
  "宽基",
  "中证2000",
  "大盘与小盘"
 ],
 "019511": [
  "宽基",
  "中证A500",
  "大盘与小盘"
 ],
 "001549": [
  "宽基",
  "上证50",
  "大盘与小盘"
 ],
 "011320": [
  "宽基",
  "上证综指",
  "大盘与小盘"
 ],
 "001593": [
  "宽基",
  "创业板",
  "大盘与小盘"
 ],
 "007465": [
  "宽基",
  "创业板50",
  "大盘与小盘"
 ],
 "011609": [
  "宽基",
  "科创50",
  "大盘与小盘"
 ],
 "012644": [
  "风格",
  "中证红利",
  "红利与国企"
 ],
 "005562": [
  "风格",
  "红利低波",
  "红利与国企"
 ],
 "006724": [
  "风格",
  "深证红利",
  "红利与国企"
 ],
 "006197": [
  "风格",
  "央企",
  "红利与国企"
 ],
 "005052": [
  "风格",
  "港股红利",
  "红利与国企"
 ],
 "008888": [
  "行业",
  "芯片",
  "科技与通信"
 ],
 "001617": [
  "行业",
  "电子",
  "科技与通信"
 ],
 "008087": [
  "行业",
  "通信5G",
  "科技与通信"
 ],
 "001630": [
  "行业",
  "计算机",
  "科技与通信"
 ],
 "012620": [
  "行业",
  "软件",
  "科技与通信"
 ],
 "008021": [
  "行业",
  "人工智能",
  "科技与通信"
 ],
 "011230": [
  "股票",
  "数字经济",
  "科技与通信"
 ],
 "008903": [
  "混合",
  "科技成长",
  "科技与通信"
 ],
 "004753": [
  "行业",
  "传媒",
  "科技与通信"
 ],
 "012729": [
  "行业",
  "游戏",
  "科技与通信"
 ],
 "012414": [
  "行业",
  "白酒",
  "消费与农业"
 ],
 "001632": [
  "行业",
  "食品饮料",
  "消费与农业"
 ],
 "002977": [
  "行业",
  "可选消费",
  "消费与农业"
 ],
 "008976": [
  "行业",
  "消费龙头",
  "消费与农业"
 ],
 "013054": [
  "行业",
  "家电",
  "消费与农业"
 ],
 "013084": [
  "行业",
  "智能家居",
  "消费与农业"
 ],
 "010770": [
  "行业",
  "农业",
  "消费与农业"
 ],
 "012725": [
  "行业",
  "畜牧养殖",
  "消费与农业"
 ],
 "002594": [
  "混合",
  "现代服务",
  "消费与农业"
 ],
 "006228": [
  "股票",
  "医疗",
  "医药健康"
 ],
 "009881": [
  "行业",
  "中证医疗",
  "医药健康"
 ],
 "000376": [
  "行业",
  "医药",
  "医药健康"
 ],
 "012738": [
  "行业",
  "创新药",
  "医药健康"
 ],
 "013416": [
  "行业",
  "医疗器械",
  "医药健康"
 ],
 "001595": [
  "行业",
  "银行",
  "金融与地产"
 ],
 "007531": [
  "行业",
  "券商",
  "金融与地产"
 ],
 "001553": [
  "行业",
  "证券保险",
  "金融与地产"
 ],
 "004643": [
  "行业",
  "房地产",
  "金融与地产"
 ],
 "004855": [
  "行业",
  "汽车",
  "制造与基建"
 ],
 "009068": [
  "行业",
  "新能源车",
  "制造与基建"
 ],
 "014881": [
  "行业",
  "机器人",
  "制造与基建"
 ],
 "020904": [
  "行业",
  "工程机械",
  "制造与基建"
 ],
 "005693": [
  "行业",
  "军工",
  "制造与基建"
 ],
 "018028": [
  "行业",
  "航空航天",
  "制造与基建"
 ],
 "005224": [
  "行业",
  "基建",
  "制造与基建"
 ],
 "004857": [
  "行业",
  "建筑材料",
  "制造与基建"
 ],
 "019887": [
  "行业",
  "交通运输",
  "制造与基建"
 ],
 "012329": [
  "行业",
  "新能源",
  "能源与材料"
 ],
 "011103": [
  "行业",
  "光伏",
  "能源与材料"
 ],
 "012863": [
  "行业",
  "电池",
  "能源与材料"
 ],
 "016186": [
  "行业",
  "电力",
  "能源与材料"
 ],
 "022873": [
  "行业",
  "公用事业",
  "能源与材料"
 ],
 "002984": [
  "行业",
  "环保",
  "能源与材料"
 ],
 "008280": [
  "行业",
  "煤炭",
  "能源与材料"
 ],
 "012538": [
  "行业",
  "化工",
  "能源与材料"
 ],
 "008190": [
  "行业",
  "钢铁",
  "能源与材料"
 ],
 "004433": [
  "行业",
  "有色金属",
  "能源与材料"
 ],
 "011036": [
  "行业",
  "稀土",
  "能源与材料"
 ],
 "006479": [
  "海外",
  "纳斯达克100",
  "海外与港股"
 ],
 "006075": [
  "海外",
  "标普500",
  "海外与港股"
 ],
 "020713": [
  "海外",
  "日经225",
  "海外与港股"
 ],
 "006327": [
  "海外",
  "中概互联",
  "海外与港股"
 ],
 "005659": [
  "海外",
  "恒生指数",
  "海外与港股"
 ],
 "012349": [
  "海外",
  "恒生科技",
  "海外与港股"
 ],
 "005814": [
  "行业",
  "港股通",
  "海外与港股"
 ],
 "017895": [
  "海外",
  "海外生物科技",
  "海外与港股"
 ],
 "007844": [
  "海外",
  "油气股票",
  "海外与港股"
 ],
 "000216": [
  "商品",
  "黄金",
  "黄金与商品"
 ],
 "021363": [
  "行业",
  "黄金股",
  "黄金与商品"
 ],
 "008828": [
  "商品",
  "能源化工期货",
  "黄金与商品"
 ],
 "110027": [
  "债券",
  "债券增强",
  "债券"
 ],
 "006646": [
  "债券",
  "短债",
  "债券"
 ],
 "006634": [
  "债券",
  "政策性金融债",
  "债券"
 ],
 "000004": [
  "债券",
  "可转债",
  "债券"
 ],
 "000128": [
  "债券",
  "短期融资券",
  "债券"
 ]
}
def request(url):
    r=requests.get(url,timeout=(6,20),headers={'User-Agent':'Mozilla/5.0','Referer':'https://fund.eastmoney.com/'})
    r.raise_for_status()
    try:return r.content.decode('utf-8-sig')
    except UnicodeError:return r.content.decode('gb18030')
def evidence(s):
    b=s.encode();sha=hashlib.sha256(b).hexdigest()
    path=Path('data/live')/(sha+'.gz')
    if not path.exists():path.write_bytes(gzip.compress(b))
    return sha
def terms(code):
    url=f'https://fundf10.eastmoney.com/jjfl_{code}.html'
    s=request(url)
    cells=[html.unescape(re.sub('<.*?>','',v)).strip() for v in re.findall(r'<td[^>]*>(.*?)</td>',s,re.S)]
    def val(k):
        return cells[cells.index(k)+1][:50] if k in cells else None
    bands=re.findall(r'<td>([^<>]{1,30}(?:天|月|年)[^<>]{0,20})</td>\s*<td>([\d.]+%)</td>',s.split('name="shfl"')[-1].split('</table>')[0])
    # Recognise only a single unconditional zero front-end fee; never infer one from the share class.
    part=s.partition('>申购费率</label>')[2].partition('</table>')[0]
    entry=' '.join(re.sub('<[^>]*>',' ',part.partition('<tbody>')[2]).split())
    zero=bool(re.fullmatch(r'--- 0(?:\.0+)?%',entry))
    return dict(zeroEntry=zero,minSell=val('最小赎回份额'),minKeep=val('部分赎回最低保留份额'),buyConfirm=val('买入确认日'),sellConfirm=val('卖出确认日'),buy=val('申购状态'),sell=val('赎回状态'),sip=val('定投状态'),minimum=val('申购起点'),sipMin=val('定投起点'),ceiling=val('日累计申购限额'),fees=bands,url=url,hash=evidence(s))
def announcements(code):
    s=request(f'https://fund.eastmoney.com/{code}.html')
    matches=re.findall(r'/gonggao/(\d{6}),(AN(\d{8})\d+)\.html[^>]*>\s*<span[^>]*>([^<]+)',s)
    with warehouse() as c:
        for k,doc,dt,title in matches:
            if k!=code:continue
            url=f'https://fund.eastmoney.com/gonggao/{code},{doc}.html'
            c.execute('insert or ignore into news values(?,?,?,?,?,?)',(url,code,'基金公告',html.unescape(title).strip(),str(datetime.strptime(dt,'%Y%m%d').date()),stamp()))
    return len(matches)
def enrich():
    with warehouse() as c:
        rows=c.execute("select url from news where source='基金公告' and code!='' order by published desc limit 100").fetchall()
    def detail(row):
        url=row[0]
        doc=url.split(',')[-1].split('.')[0]
        try:
            body=json.loads(request(f'https://np-cnotice-stock.eastmoney.com/api/content/ann?art_code={doc}&page_index=1&client_source=web'))['data']
            if body['art_code']!=doc or not body['notice_title']:return
            with warehouse() as c:
                c.execute("update news set headline=?,source='基金公告原文',published=?,seen=? where url=?",(body['notice_title'][:200],body['notice_date'][:10],stamp(),url))
        except Exception:return
    with ThreadPoolExecutor(3) as pool:list(pool.map(detail,rows))
def news():
    url='https://np-listapi.eastmoney.com/comm/web/getNewsByColumns?client=web&biz=web_news_col&column=350&page_index=1&page_size=60&req_trace=1'
    raw=json.loads(request(url))['data']['list']
    n=0
    with warehouse() as c:
        for x in raw:
            if not re.fullmatch(r'https://[\w-]+\.eastmoney\.com/a/\d+\.html',x['uniqueUrl']):continue
            pub=x['showTime']
            if pub>stamp()[:19].replace('T',' '):continue
            c.execute('insert or ignore into news values(?,?,?,?,?,?)',(x['uniqueUrl'],'',x.get('mediaName') or '东方财富',html.unescape(re.sub('<.*?>','',x['title']))[:150],pub,stamp()))
            n+=1
    if not n:raise ValueError('empty news')
    return n
def fetch(code):
    try:
        raw=request(f'https://fund.eastmoney.com/pingzhongdata/{code}.js')
        name=re.search(r'var fS_name\s*=\s*"([^"]+)"',raw)[1]
        if re.search(r'var fS_code\s*=\s*"(\d+)"',raw)[1]!=code:raise ValueError('code')
        rows=json.loads(re.search(r'var Data_netWorthTrend\s*=\s*(\[.*?\]);',raw)[1])
        ts=stamp()
        nav=[(code,str(datetime.fromtimestamp(x['x']/1000,Z).date()),float(x['y']),float(x['equityReturn'] or 0),ts) for x in rows]
        if len(nav)<260 or nav[-1][1]>ts[:10] or min(x[2] for x in nav)<=0 or any(a[1]>=b[1] for a,b in zip(nav,nav[1:])):raise ValueError('bad series')
        try:t=terms(code)
        except Exception:t={}
        try:notices=announcements(code)
        except Exception:notices=0
        kind,sector,group=UNIVERSE[code]
        item=dict(code=code,group=group,name=name,kind=kind,sector=sector,day=nav[-1][1],price=nav[-1][2],change=nav[-1][3],terms=t,notices=notices,hash=evidence(raw),updated=ts)
        with warehouse() as c:
            old=c.execute('select max(day) from navs where code=?',(code,)).fetchone()[0]
            if old and old>item['day']:raise ValueError('stale feed')
            c.executemany('insert into navs values(?,?,?,?,?) on conflict(code,day) do update set price=excluded.price,change=excluded.change,known=excluded.known where price<>excluded.price or change<>excluded.change',nav)
            c.execute('insert or replace into fund values(?,?,?)',(code,dump(item),ts))
            c.execute('insert or ignore into releases values(?,?,?)',(code,ts,dump(item)))
        print(code,name,item['day'],t.get('buy'),notices,flush=True)
        return code if not t.get('buy') else None
    except Exception as e:
        print(code,repr(e),flush=True);return code
if __name__=='__main__':
    migrate();Path('data/live').mkdir(exist_ok=True)
    try:audit('news','ok',news())
    except Exception as e:audit('news','failed',str(e));print('news',e)
    if '--news' not in sys.argv:
        with ThreadPoolExecutor(3) as pool:bad=list(filter(bool,pool.map(fetch,UNIVERSE)))
        audit('funds','partial' if bad else 'ok',bad)
        enrich()
