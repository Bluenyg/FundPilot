"""Append first-seen low-zone observations, then settle after 20 NAV changes.
This is gross research performance with a delayed starting NAV, not an order ledger.
"""
from math import prod
from backend.portfolio import market
from backend.decision import inspect
from backend.opportunity import rank_candidates
from backend.warehouse import warehouse,stamp,dump,audit
from datetime import date

def track(c,ts):
    c.execute("""create table if not exists forward_checks(
       code text,asof text,recorded text,signal text,body text,entryday text,exitday text,gross real,
       primary key(code,asof))""")
    funds=market(c)
    checks=[inspect(f,date.fromisoformat(ts[:10]),10) for f in funds.values()]
    order=rank_candidates(checks,funds,set())
    for r in checks:
        if r['lowZone'] and r['code'] in order:
            body=dict(group=funds[r['code']]['group'],place=r['place'],score=r['score'],est=r['mid'],low=r['low'],short=r['short'],long=r['long'])
            c.execute('insert or ignore into forward_checks(code,asof,recorded,signal,body) values(?,?,?,?,?)',
                (r['code'],r['day'],ts,'rebound' if r['rebound'] else 'wait',dump(body)))
    pending=c.execute('select code,asof,recorded from forward_checks where gross is null').fetchall()
    for code,asof,when in pending:
        marks=c.execute('select day,change from navs where code=? and day>? and day<=? order by day limit 21',(code,when[:10],ts[:10])).fetchall()
        if len(marks)<21:continue
        gross=round(100*(prod(1+x[1]/100 for x in marks[1:])-1),4)
        c.execute('update forward_checks set entryday=?,exitday=?,gross=? where code=? and asof=? and gross is null',(marks[0][0],marks[-1][0],gross,code,asof))

if __name__=='__main__':
    with warehouse() as c:
        c.execute('begin immediate')
        track(c,stamp())
