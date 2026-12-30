import json,duckdb
from pathlib import Path
from datetime import date,timedelta
from functools import lru_cache
from .engine import replay,summary,STRATS

CODES=('005658','006382','012644')
def catalog():
    return {k:json.loads(Path(f'data/{k}.json').read_text()) for k in CODES if Path(f'data/{k}.json').exists()}

@lru_cache(16)
def history(sha):
    with duckdb.connect() as db:
        rows=db.execute('SELECT day,price,event FROM read_parquet(?) ORDER BY day',[f'data/{sha}.parquet']).fetchall()
    return [date.fromisoformat(r[0]) for r in rows],[r[1] for r in rows],[float(r[2]) for r in rows]

def compare(p):
    data=history(p['snapshot'])
    days=(date.fromisoformat(p['due'])-date.fromisoformat(p['created'])).days
    dates=data[0]
    starts=[d for i,d in enumerate(dates) if i>=60 and d.month!=dates[i-1].month and d+timedelta(days=days)<=dates[-1]]
    scores={}
    for k in STRATS:
        rows=[replay(p,data,d,k,False) for d in starts]
        non=[]
        for row in rows:
            if not non or row['start']>non[-1]['end']:non.append(row)
        scores[k]=dict(**summary(rows),independent=summary(non),years={y:summary([x for x in rows if x['start'][:4]==y]) for y in sorted({x['start'][:4] for x in rows})})
    return dict(scores=scores,first=str(dates[0]),latest=str(dates[-1]-timedelta(days=days)),
                example=str(starts[-1]) if starts else None)
