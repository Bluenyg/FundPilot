from pathlib import Path
import json,re,hashlib,requests,duckdb
from datetime import datetime,timezone,timedelta
Z=timezone(timedelta(hours=8))
def ingest(code):
    url='https://fund.eastmoney.com/pingzhongdata/'+code+'.js'
    data=requests.get(url,timeout=25)
    data.raise_for_status()
    raw=data.content.decode('utf8')
    name=re.search(r'var fS_name\s*=\s*"([^"]+)"',raw)[1]
    assert code in raw[:600] and ('红利' in name or '华夏' in name)
    rows=json.loads(re.search(r'var Data_netWorthTrend\s*=\s*(\[.*?\]);',raw)[1])
    now=datetime.now(Z)
    sha=hashlib.sha256(data.content).hexdigest()
    root=Path('data')
    root.mkdir(exist_ok=True)
    source_hash=sha
    db=duckdb.connect()
    db.execute("create table nav(day varchar primary key, price double, event varchar, available varchar)")
    items=[]
    accum=dict(json.loads(re.search(r'var Data_ACWorthTrend\s*=\s*(\[.*?\]);',raw)[1]))
    prev=0
    for x in rows:
        d=datetime.fromtimestamp(x['x']/1000,Z).date().isoformat()
        if d>=now.date().isoformat():continue
        assert x['y']>0
        spread=round(accum[x['x']]-x['y'],6)
        div=round(spread-prev,6) if items else 0
        if div<0 or (x.get('unitMoney') and not div):raise ValueError('Unresolved event '+d)
        items.append([d,x['y'],str(div),d+'T23:59:59+08:00'])
        prev=spread
    assert len(items)>260 and all(a[0]<b[0] for a,b in zip(items,items[1:]))
    current=root/(code+'.json')
    if current.exists():
        old=json.loads(current.read_text())
        if old['end']>items[-1][0] or old['count']>len(items):raise ValueError('Snapshot regression')
    sha=hashlib.sha256((source_hash+items[-1][0]+'-V2').encode()).hexdigest()
    if current.exists() and old['sha']==sha:return
    (root/(sha+'.raw')).write_bytes(data.content)
    db.executemany('insert into nav values (?,?,?,?)',items)
    db.execute(f"copy (select * from nav order by day) to 'data/{sha}.parquet' (format parquet)")
    m=dict(code=code,name=name,url=url,sha=sha,raw_sha=source_hash,fetched=now.isoformat(),end=items[-1][0],count=len(items),events=sum(float(x[2])>0 for x in items))
    print(m,flush=True)
    (root/(sha+'.json')).write_text(json.dumps(m,ensure_ascii=False),encoding='utf8')
    tmp=root/(code+'.tmp')
    tmp.write_text(json.dumps(m))
    tmp.replace(root/(code+'.json'))
if __name__=='__main__':
    for code in ('005658','006382','012644'):
        try:ingest(code)
        except Exception as e: print(code,e)

