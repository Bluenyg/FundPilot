import hashlib,hmac,time,secrets
from fastapi import APIRouter,Request,Response,HTTPException
from pydantic import BaseModel,Field
from .store import db,digest,account
router=APIRouter()
class Credentials(BaseModel):
    username:str=Field(pattern=r'^[a-zA-Z0-9_\-\p{Han}]{3,24}$')
    password:str=Field(min_length=8,max_length=96)
def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=32768,r=8,p=2,maxmem=67108864).hex()
@router.post('/register')
@router.post('/login')
def signin(item:Credentials,request:Request,response:Response):
    name=item.username.lower()
    with db() as c:
        if request.url.path=='/register':
            salt=secrets.token_hex(16)
            if not c.execute('insert or ignore into users values(?,?,?)',(name,salt,derive(item.password,salt))).rowcount:
                raise HTTPException(409,'用户名已被注册')
        else:
            row=c.execute('select salt,secret from users where name=?',(name,)).fetchone()
            test=derive(item.password,row[0] if row else '00'*16)
            if not row or not hmac.compare_digest(test,row[1]):raise HTTPException(401,'用户名或密码不正确')
        token=secrets.token_urlsafe(32)
        c.execute('delete from sessions where expires<?',(time.time(),))
        c.execute('insert into sessions values(?,?,?)',(digest(token),name,time.time()+604800))
        response.set_cookie('sid',token,httponly=True,secure=request.headers.get('host','').split(':')[0] not in ('localhost','127.0.0.1','testserver'),samesite='strict',max_age=604800)
    if request.query_params.get('start')=='1':
        return request.app.state.bootstrap(name)
    return {'user':name}
@router.post('/logout')
def logout(r:Request,response:Response):
    with db() as c:c.execute('delete from sessions where token=?',(digest(r.cookies.get('sid','')),))
    response.delete_cookie('sid')
    return {'ok':True}
