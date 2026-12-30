import os,tempfile,unittest
from datetime import timedelta
from fastapi.testclient import TestClient
from backend.store import now
from unittest.mock import patch
class API(unittest.TestCase):
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,FP_DB=tmp+'/test.db'):
            from backend.main import app
            from backend.store import init
            init()
            a=TestClient(app);b=TestClient(app)
            for client,name in [(a,'testa'),(b,'testb')]:
                assert client.post('/register',json=dict(username=name,password='only-for-testing')).status_code==200
            p=dict(due=str(now().date()+timedelta(days=90)),capital=1000,goal=20,loss=30,budget=300,reserve=700,code='005658')
            h={'Idempotency-Key':'testing-a'}
            r=a.post('/plans',headers=h,json=p).json()
            self.assertEqual(r,a.post('/plans',headers=h,json=p).json())
            self.assertEqual(a.post('/plans',headers=h,json=dict(p,goal=50)).status_code,409)
            payload=dict(plan=r['id'],snapshot=r['params']['snapshot'],strategy='once',start=r['example'])
            sim=a.post('/simulate',headers=h,json=payload).json()
            self.assertEqual(sim,a.post('/simulate',headers=h,json=payload).json())
            self.assertEqual(b.get('/ledger/'+sim['id']).status_code,404)
            self.assertEqual(b.get('/decisions/'+r['id']).status_code,404)
            self.assertEqual(len(a.get('/me').json()['records']),2)
