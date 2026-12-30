import sqlite3,secrets,time,json,os,hashlib
from datetime import datetime,timezone,timedelta
from fastapi import HTTPException,Request
from contextlib import contextmanager

def now():return datetime.now(timezone(timedelta(hours=8)))
def uid():return secrets.token_hex(16)
def digest(x):return hashlib.sha256(x.encode()).hexdigest()
@contextmanager
def db():
    c=sqlite3.connect(os.getenv('FP_DB','data/accounts.sqlite3'),timeout=15)
    try:
        with c:yield c
    finally:c.close()
def init():
    with db() as c:
        c.executescript("""
        pragma journal_mode=WAL;
        create table if not exists users(name text primary key,salt text,secret text);
        create table if not exists sessions(token text primary key,owner text,expires real);
        create table if not exists records(id text primary key,owner text,kind text,idem text,signature text,body text, unique(owner,kind,idem));
        create index if not exists lookup on records(owner,kind);
        """)
def account(r:Request):
    with db() as c:
        row=c.execute('select owner from sessions where token=? and expires>?',(digest(r.cookies.get('sid','')),time.time())).fetchone()
    if not row:raise HTTPException(401,'请先登录')
    return row[0]
def get(owner,kind,ident):
    with db() as c:
        row=c.execute('select body from records where owner=? and kind=? and id=?',(owner,kind,ident)).fetchone()
    if not row:raise HTTPException(404,'记录不存在')
    return json.loads(row[0])
def persist(owner,kind,key,body,build):
    sig=digest(body.model_dump_json())
    def existing(c):
        row=c.execute('select signature,body from records where owner=? and kind=? and idem=?',(owner,kind,key)).fetchone()
        if row:
            if row[0]!=sig:raise HTTPException(409,'幂等键已用于其他请求')
            return json.loads(row[1])
    with db() as c:
        obj=existing(c)
        if obj:return obj
        if c.execute('select count(*) from records where owner=?',(owner,)).fetchone()[0]>=1000:raise HTTPException(429,'已达到研究账户记录上限')
    obj=dict(id=uid(),time=now().isoformat(timespec='seconds'),revision=os.getenv('FP_REV','dev'),seed=42,engine='E1',**build())
    with db() as c:
        c.execute('insert or ignore into records values(?,?,?,?,?,?)',(obj['id'],owner,kind,key,sig,json.dumps(obj,ensure_ascii=False)))
        return existing(c)
