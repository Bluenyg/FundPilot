"""Offline FinBERT inference on published Chinese headlines. No user data sent."""
from datetime import datetime,timedelta
import hashlib, json
from pathlib import Path
from backend.warehouse import Z,warehouse,dump,stamp,audit

REV='e91b1a3af10e1e8c9c03429d3cd7d5e9a1c8000d'
CHECK='0c25b105902f90d1e039d511944af4f49d1490f6698e701f2704a714ca74e66b'
ROOT=Path('models/finbert-zh')

def run():
    now=datetime.now(Z)
    with warehouse() as c:
        c.execute('create table if not exists news_tone(url text primary key,headline text,version text,generated text,body text)')
        rows=c.execute("""select n.url,n.headline from news n left join news_tone t
                  on n.url=t.url and n.headline=t.headline and t.version=?
                  where n.code='' and t.url is null and n.published>=? and n.published<=? and n.seen<=?
                  order by n.published desc limit 2000""",(REV,(now-timedelta(hours=72)).strftime('%Y-%m-%d %H:%M:%S'),now.strftime('%Y-%m-%d %H:%M:%S'),now.isoformat())).fetchall()
    if not rows:return
    with (ROOT/'model.safetensors').open('rb') as src:
        if hashlib.file_digest(src,'sha256').hexdigest()!=CHECK:raise ValueError('FinBERT file mismatch')
    import torch
    from transformers import BertTokenizer,BertForSequenceClassification
    torch.set_num_threads(3)
    tok=BertTokenizer.from_pretrained(str(ROOT),local_files_only=True)
    net=BertForSequenceClassification.from_pretrained(str(ROOT),local_files_only=True,use_safetensors=True).eval()
    if [net.config.id2label[i] for i in range(3)]!=['Neutral','Positive','Negative']:raise ValueError('Unknown labels')
    data=[]
    with torch.inference_mode():
        for i in range(0,len(rows),24):
            part=rows[i:i+24]
            ids=tok([r[1] for r in part],padding=True,truncation=True,max_length=128,return_tensors='pt')
            dist=net(**ids).logits.softmax(-1).tolist()
            for (url,title),p in zip(part,dist):
                label=['中性','偏积极','偏消极'][p.index(max(p))]
                data.append((url,title,REV,stamp(),dump(dict(label=label,margin=round(p[1]-p[2],4)))))
    with warehouse() as c:
        c.executemany('insert or replace into news_tone values(?,?,?,?,?)',data)
    audit('tone','ok',dict(n=len(data),version=REV))
    print('FinBERT processed:',len(data))
if __name__=='__main__':
    try:run()
    except Exception as exc:
        audit('tone','failed',str(exc)[:160]);raise
