import os, tempfile, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.store import now
from datetime import timedelta

class Speed(unittest.TestCase):
    def test_bootstrap_refresh_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,FP_DB=tmp+'/test.sqlite',FP_LIVE=tmp+'/markets.sqlite'):
            from backend.main import app
            from backend.store import init
            from backend.warehouse import warehouse,migrate
            init()
            migrate()
            with warehouse() as c:
                c.execute("attach database 'data/live.sqlite3' as src")
                for table in ('fund','navs','inference'):
                    c.execute(f"insert into main.{table} select * from src.{table} where code='005658'")
            a,b=TestClient(app),TestClient(app)
            shell=a.get('/')
            self.assertEqual(a.get('/',headers={'If-None-Match':shell.headers['etag']}).status_code,304)
            self.assertIn('sha256-',shell.headers['content-security-policy'])
            for client,name in [(a,'appuser1'),(b,'appuser2')]:
                res=client.post('/register?start=1',json=dict(username=name,password='test-password'))
                self.assertEqual(res.headers['cache-control'],'no-store')
                self.assertEqual(res.json()['me']['user'],name)
            data=a.get('/start').json()
            self.assertIn('005658',data['feed']['funds'])
            known=data['feed']['version']
            endpoint='/live/update?known='+known
            payload=dict(action='start',amount=1087,goal=20,loss=30,code='005658',due=str(now().date()+timedelta(days=90)))
            result=a.post(endpoint,json=payload,headers={'Idempotency-Key':'test-fast-update'}).json()
            self.assertEqual(result['config']['cash'],1087)
            self.assertNotIn('funds',result)
            self.assertIsNone(b.get('/start').json()['feed']['config'])
            self.assertNotIn('funds',a.get('/live?compact=true&known='+known).json())
            self.assertIn('funds',a.get('/live?compact=true&known=outdated').json())
            self.assertNotEqual(a.get('/').headers['etag'],shell.headers['etag'])
            a.post('/logout',json={})
            self.assertEqual(a.get('/start').status_code,401)
            self.assertEqual(b.get('/start').json()['me']['user'],'appuser2')
