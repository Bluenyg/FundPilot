import os,sqlite3,json
from contextlib import contextmanager
from datetime import timezone,timedelta,datetime
Z=timezone(timedelta(hours=8))
def stamp():return datetime.now(Z).isoformat(timespec='seconds')
def dump(x):return json.dumps(x,ensure_ascii=False,allow_nan=False)
@contextmanager
def warehouse():
    c=sqlite3.connect(os.getenv('FP_LIVE','data/live.sqlite3'),timeout=30)
    c.row_factory=sqlite3.Row
    try:
        with c:yield c
    finally:c.close()
def migrate():
    with warehouse() as c:
        c.executescript("""
        pragma journal_mode=WAL;
        create table if not exists fund(code text primary key,info text,updated text);
        create table if not exists navs(code text,day text,price real,change real,known text,primary key(code,day));
        create table if not exists releases(code text,time text,body text,primary key(code,time));
        create table if not exists news(url text primary key,code text,source text,headline text,published text,seen text);
        create index if not exists headlines on news(published desc);
        create table if not exists inference(code text,day text,version text,generated text,body text,primary key(code,day,version));
        create table if not exists checks(time text,job text,status text,body text);
        create table if not exists monitors(owner text primary key,config text,updated text);
        create table if not exists journal(owner text,key text,logged text,body text,primary key(owner,key));
        create table if not exists briefs(owner text,day text,stamp text,body text,primary key(owner,day,stamp));
        """)
def audit(job,status,body):
    with warehouse() as c:c.execute('insert into checks values(?,?,?,?)',(stamp(),job,status,dump(body)))
