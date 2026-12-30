"""Refresh research snapshots; record rolling paper cohorts separately from user accounts."""
from pathlib import Path
import json,os,shutil,sqlite3,subprocess
from datetime import date,timedelta,datetime
from .fetch import ingest,Z
from backend.market import catalog,history,CODES
from backend.engine import replay,STRATS

def run():
    if shutil.disk_usage('.').free<2*1024**3:raise RuntimeError('Disk space below 2 GiB')
    now=datetime.now(Z)
    errors=[]
    db=sqlite3.connect('data/forward.sqlite3')
    db.executescript("""
    CREATE TABLE IF NOT EXISTS cohorts(code TEXT,start TEXT,opening TEXT,version TEXT,prices TEXT,result TEXT, PRIMARY KEY(code,start));
    CREATE TABLE IF NOT EXISTS audits(day TEXT,code TEXT,meta TEXT,errors TEXT,PRIMARY KEY(day,code));
    """)
    version=subprocess.check_output(['git','log','-1','--format=%H','--','backend/engine.py'],text=True).strip()
    for code in CODES:
        try:
            ingest(code)
            meta=catalog()[code]
            series=history(meta['sha'])
            dates,prices,divs=series
            if (now.date()-dates[-1]).days>7:raise ValueError('stale snapshot')
            with db:
                # Start at the next calendar day. All four candidate policies are locked.
                start=now.date()+timedelta(days=1)
                db.execute('insert or ignore into cohorts values(?,?,?,?,?,NULL)',(code,str(start),meta['sha'],version,'{}'))
                for s,v,cache in db.execute('select start,version,prices from cohorts where code=? and result is null',(code,)).fetchall():
                    opening=date.fromisoformat(s)
                    due=opening+timedelta(days=90)
                    observed=json.loads(cache)
                    for d,x,y in zip(dates,prices,divs):
                        if opening-timedelta(days=55)<=d<=due+timedelta(days=15):
                            observed.setdefault(str(d),[x,y,meta['sha']])
                    result=None
                    if dates[-1]>=due:
                        keys=sorted(observed)
                        paths=([date.fromisoformat(k) for k in keys],[observed[k][0] for k in keys],[observed[k][1] for k in keys])
                        p=dict(created=s,due=str(due),code=code,capital=1000,loss=30,goal=20,reserve=700,budget=300,stress=10,buffer=0,rigid=False,extra=0,fee=1.5,delay=0,trail=False)
                        if v!=version and subprocess.run(['git','diff','--quiet',v,version,'--','backend/engine.py']).returncode:raise ValueError('Version changed, manual review required')
                        result=json.dumps([replay(p,paths,opening,k,False) for k in STRATS])
                    db.execute('update cohorts set prices=?,result=? where code=? and start=?',(json.dumps(observed),result,code,s))
            print(code,meta['end'],'OK')
        except Exception as e:
            errors.append((code,str(e)))
        with db:db.execute('insert or ignore into audits values(?,?,?,?)',(now.isoformat(),code,json.dumps(catalog().get(code)),json.dumps([e for c,e in errors if c==code])))
    db.close()
    if errors:raise RuntimeError(errors)
if __name__=='__main__':run()
