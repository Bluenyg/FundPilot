from datetime import timedelta,datetime
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.warehouse import warehouse,Z,migrate
from backend.store import init
from backend.portfolio import mark_all
from backend.main import app

class Controls(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=patch.dict('os.environ',FP_DB=tmp.name+'/test.sqlite',FP_LIVE=tmp.name+'/markets.sqlite')
        env.start()
        self.addCleanup(env.stop)
        init()
        migrate()
        with warehouse() as c:
            c.execute("attach database 'data/live.sqlite3' as src")
            for table in ('fund','navs','inference'):
                c.execute(f"insert into main.{table} select * from src.{table} where code in ('005658','001617')")
        self.day=datetime.now(Z).date()
        self.count=0
        self.a=TestClient(app)
        self.b=TestClient(app)
        self.initial=dict(amount=1000,goal=20,loss=30,instalment=100,interval=7,due=str(self.day+timedelta(days=90)))
        for client,username in [(self.a,'controls1'),(self.b,'controls2')]:
            r=client.post('/register?start=1',json=dict(username=username,password='test-password'))
            self.assertEqual(r.status_code,200)
            data=self.send(client,'start','',**self.initial)
            if client is self.a:self.rev=data['revision']
    def send(self,client,action,revision,status=200,key=None,code='005658',**kw):
        self.count+=1
        r=client.post('/live/update',json=dict(action=action,code=code,revision=revision,**kw),headers={'Idempotency-Key':key or f'control-test-{self.count}'})
        self.assertEqual(r.status_code,status,r.text[:300])
        return r.json()
    def test_funds(self):
        a=self.a
        top=self.send(a,'deposit',self.rev,amount=50.35,key='deposit-01')
        again=self.send(a,'deposit',self.rev,amount=50.35,key='deposit-01')
        self.assertEqual(again['config']['cash'],1050.35)
        self.send(a,'withdraw',self.rev,409,amount=20)
        self.send(a,'withdraw',top['revision'],422,amount=1050.36)
        end=self.send(a,'withdraw',top['revision'],amount=1050.35)
        self.assertEqual(end['config']['cash'],0)
        self.assertEqual(end['mark']['pnl'],0)
        restored=self.send(a,'undo',end['revision'])
        self.assertEqual(restored['config']['cash'],1050.35)
        earned=self.send(a,'dividend',restored['revision'],amount=12)
        withdrawn=self.send(a,'withdraw',earned['revision'],amount=1062.35)
        self.assertEqual(withdrawn['mark']['pnl'],12)
    def test_stop_resume(self):
        a=self.a
        stopped=self.send(a,'stop',self.rev)
        self.assertEqual(stopped['mark']['decision']['action'],'stopped')
        self.assertIsNone(stopped['mark']['decision']['nextWindow'])
        self.send(a,'skip',stopped['revision'],422)
        self.send(a,'resume',stopped['revision'],422,next=str(self.day-timedelta(days=1)))
        edited=self.send(a,'edit',stopped['revision'],**self.initial)
        self.assertTrue(edited['config']['stopped'])
        mark_all()
        data=a.get('/live').json()
        self.assertTrue(data['config']['stopped'])
        self.assertEqual(data['mark']['review'],0)
        self.assertGreater(len(data['history']),len(edited['history']))
        when=str(self.day+timedelta(days=5))
        resumed=self.send(a,'resume',data['revision'],next=when)
        self.assertFalse(resumed['config']['stopped'])
        self.assertEqual(resumed['config']['next'],when)
    def test_deletion(self):
        a=self.a
        self.send(a,'delete',self.rev,422)
        self.send(self.b,'delete',self.rev,409,confirm='删除')
        frozen=self.send(a,'freeze',self.rev,amount=50)
        self.send(a,'delete',self.rev,409,confirm='删除')
        removed=self.send(a,'delete',frozen['revision'],confirm='删除')
        self.assertIsNone(removed['config'])
        self.assertIsNone(removed['mark'])
        self.assertFalse(removed['history'] or removed['journal'])
        mark_all()
        self.assertIsNone(a.get('/start').json()['feed']['config'])
        self.assertEqual(self.b.get('/live').json()['config']['cash'],1000)
        new=self.send(a,'start','',**self.initial)
        self.send(a,'delete',frozen['revision'],409,confirm='删除')
        self.assertEqual(len(new['journal']),1)
        self.assertEqual(new['config']['frozen'],0)

    def test_independent_schedules(self):
        rev=self.rev
        def act(kind,code='001617',status=200,**kw):
            nonlocal rev
            data=self.send(self.a,kind,rev,status=status,code=code,**kw)
            if status==200:rev=data['revision']
            return data
        plan=dict(instalment=65,interval=14,next=str(self.day))
        added=act('add_sip',**plan)
        self.assertEqual([r['code'] for r in added['mark']['schedules']],['005658','001617'])
        act('add_sip',status=422,**plan)
        self.assertEqual(len(self.b.get('/live').json()['mark']['schedules']),1)
        act('stop')
        m=act('edit_sip',**dict(plan,instalment=70))
        self.assertTrue(m['mark']['schedules'][1]['stopped'])
        self.assertEqual(m['mark']['schedules'][0]['instalment'],100)
        act('resume',next=str(self.day))
        act('freeze',amount=70)
        m=act('freeze','005658',amount=100)
        self.assertEqual(m['config']['frozen'],170)
        m=act('buy',amount=70,qty=40,date=str(self.day))
        self.assertEqual(m['config']['cash'],830)
        self.assertEqual(m['config']['frozen'],100)
        self.assertEqual(m['config']['next'],str(self.day))
        self.assertEqual(m['mark']['schedules'][1]['next'],str(self.day+timedelta(days=14)))
        m=act('cancel','005658')
        self.assertEqual(m['config']['cash'],930)
        m=act('skip','005658')
        self.assertEqual(m['config']['next'],str(self.day+timedelta(days=7)))
        act('remove_sip',status=422)
        m=act('remove_sip',confirm='删除')
        self.assertEqual(len(m['config']['lots']),1)
        act('undo')
        m=act('remove_sip','005658',confirm='删除')
        self.assertEqual(m['config']['code'],'001617')
        self.assertEqual(m['config']['instalment'],70)
        act('remove_sip',status=422,confirm='删除')
