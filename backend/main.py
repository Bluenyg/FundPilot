from datetime import date
from typing import Literal,Annotated
from pathlib import Path
from collections import deque
from threading import BoundedSemaphore
import time,json,hashlib,base64,re,gzip
from functools import lru_cache
from fastapi import Response
from fastapi.responses import HTMLResponse
from fastapi import FastAPI,HTTPException,Depends,Header,Request
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel,Field,ConfigDict
from .store import init,db,account,persist,get,now
from .market import catalog,history,compare
from .engine import decision,replay
from .auth import router

init()
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(GZipMiddleware,minimum_size=1200,compresslevel=5)
app.include_router(router)
from .live import router as live_router, migrate
migrate()
app.include_router(live_router)
User=Annotated[str,Depends(account)]
Key=Annotated[str,Header(alias='Idempotency-Key',min_length=8,max_length=100)]
Money=Annotated[float,Field(ge=0,le=10000000,allow_inf_nan=False)]
class Plan(BaseModel):
    model_config=ConfigDict(extra='forbid')
    capital:Money
    goal:Money
    loss:Money
    budget:Money
    reserve:Money
    due:date
    code:Literal['005658','006382','012644']
    extra:Money=0
    extraDay:int=Field(default=30,ge=1,le=365)
    rigid:bool=False
    buffer:Money=0
    stress:int=Field(default=10,ge=5,le=50)
    delay:int=Field(default=0,ge=0,le=10)
    fee:float=Field(default=1.5,ge=0,le=5)
    trail:bool=False
class Simulation(BaseModel):
    plan:str
    snapshot:str
    start:date
    strategy:Literal['cash','once','split','trend']
queue=deque()
jobs=BoundedSemaphore(2)
@app.middleware('http')
async def protections(r:Request,call_next):
    if r.method=='POST':
        if r.headers.get('content-type','').split(';')[0]!='application/json' or r.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'仅允许本站提交 JSON'},403)
        size=r.headers.get('content-length','')
        if not size.isdigit() or len(size)>5 or int(size)>8192:return JSONResponse({'detail':'请求体过大'},413)
        t=time.monotonic()
        while queue and t-queue[0]>60:queue.popleft()
        if len(queue)>=100:return JSONResponse({'detail':'请求过多，请稍后重试'},429)
        queue.append(t)
    resp=await call_next(r)
    policy=resp.headers.get("x-bundle-policy","")
    if policy:del resp.headers["x-bundle-policy"]
    resp.headers.update({'Content-Security-Policy':f"default-src 'self'; img-src 'self' data:; script-src 'self' {policy}; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",'Cache-Control':'private, no-cache' if policy else 'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'})
    return resp
@app.exception_handler(RequestValidationError)
async def invalid(r,e):return JSONResponse({'detail':'输入格式有误，请核对金额、日期或账号长度'},422)
@app.get('/health')
def health():
    from .warehouse import warehouse
    with warehouse() as c:
        return {'ok':True,'funds':c.execute('select count(*) from fund').fetchone()[0],'backtest':len(catalog())}
@app.get('/me')
def me(user:User):
    with db() as c:
        recs=c.execute("""select id,kind,json_extract(body,'$.time'),json_extract(body,'$.strategy'),
        json_extract(body,'$.start'),json_extract(body,'$.params.capital'),json_extract(body,'$.params.goal')
        from records where owner=? order by rowid desc""",(user,)).fetchall()
    return dict(user=user,today=str(now().date()),funds=catalog(),records=recs)
@app.get('/start')
def start(user:User):
    from .live import live
    u=me(user)
    def latest(kind):
        return next((get(user,kind,r[0]) for r in u['records'] if r[1]==kind),None)
    return dict(me=u,feed=live(user,compact=True),plan=latest('plan'),ledger=latest('run'),report=report(user))

app.state.bootstrap=start

@app.post('/plans')
def plans(item:Plan,user:User,key:Key):
    def build():
        today=now().date()
        days=(item.due-today).days
        if not 7<=days<=365 or (item.extra and item.extraDay>=days):raise HTTPException(422,'用款日需在 7 至 365 天内，追加日应早于到期日')
        if item.capital<1 or item.goal<=0 or max(item.reserve,item.loss,item.budget)>item.capital:
            raise HTTPException(422,'本金至少 1 元，目标须为正，预算、容亏与保留现金均不得超过本金')
        p=item.model_dump(mode='json')
        if any(abs(p[k]*100-round(p[k]*100))>0.00001 for k in ('capital','goal','reserve','budget','buffer','loss','extra')):
            raise HTTPException(422,'金额最多保留两位小数')
        meta=catalog().get(item.code)
        if not meta:raise HTTPException(503,'快照缺失，暂停模拟')
        p.update(created=str(today),snapshot=meta['sha'])
        if not jobs.acquire(False):raise HTTPException(429,'正在回放其他计划，请稍后重试')
        try:return dict(params=p,source=meta,decision=decision(p,today),**compare(p))
        finally:jobs.release()
    return persist(user,'plan',key,item,build)
@app.get('/decisions/{ident}')
def decisions(ident:str,user:User):return get(user,'plan',ident)
@app.post('/simulate')
def simulate(item:Simulation,user:User,key:Key):
    def build():
        plan=get(user,'plan',item.plan)
        p=plan['params']
        if item.snapshot!=p['snapshot']:raise HTTPException(409,'行情快照不匹配')
        try:return dict(plan=item.plan,params=p,**replay(p,history(p['snapshot']),item.start,item.strategy))
        except ValueError as e:raise HTTPException(422,str(e))
    return persist(user,'run',key,item,build)
@app.get('/ledger/{ident}')
def ledger(ident:str,user:User):return get(user,'run',ident)
@app.get('/research')
def report(user:User):
    f=Path('research/report.json')
    return json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
@lru_cache(maxsize=2)
def bundle(guest):
    # Inline only trusted build artifacts so one tunnel response renders the whole shell.
    folder=Path("frontend/public")
    template=(folder/"index.html").read_text(encoding="utf8")
    css="\n".join((folder/n).read_text(encoding="utf8") for n in ["style.css","live.css","guide.css"])
    picture="data:image/svg+xml;base64,"+base64.b64encode((folder/"pilot.svg").read_bytes()).decode()
    js=(folder/"app.js").read_text(encoding="utf8").replace("/static/pilot.svg",picture).replace("</script","<\\/script")
    shell=re.sub(r'<link\s+rel="stylesheet"[^>]*>|<script[^>]*></script>',"",template)
    shell=shell.replace("</head>",f'<link rel="icon" href="{picture}"><style>{css}</style></head>')
    if guest:shell=shell.replace("<html ",'<html data-guest="yes" ',1)
    token=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    raw=shell.replace("</body>",f'<script>{js}</script></body>').encode()
    return raw,gzip.compress(raw,compresslevel=7,mtime=0),"'sha256-"+token+"'",'W/"'+hashlib.sha256(raw).hexdigest()+'"'

@app.get('/')
def home(r:Request):
    raw,compressed,policy,etag=bundle(not r.cookies.get("sid"))
    headers={"X-Bundle-Policy":policy,"ETag":etag,"Vary":"Accept-Encoding"}
    if etag in r.headers.get("if-none-match","").split(", "):
        return Response(status_code=304,headers=headers)
    if 'gzip' in r.headers.get('accept-encoding',''):
        headers['Content-Encoding']='gzip'
        raw=compressed
    return HTMLResponse(raw,headers=headers)
app.mount('/static',StaticFiles(directory='frontend/public'))
