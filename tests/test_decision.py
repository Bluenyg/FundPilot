from datetime import datetime,date
from unittest import TestCase
from copy import deepcopy
from backend.decision import decide,rate,offset

class Decisions(TestCase):
    def setUp(self):
        self.day='2026-12-29'
        self.c=dict(code='000001',principal=1000,cash=1000,lots=[],frozen=0,transit=0,pendingCode='',breach=False,due='2027-03-29',stress=10,next=self.day,instalment=100,reserve=700,goal=20,loss=30,buffer=0,rigid=False)
        self.f=dict(code='000001',observations=61,name='测试',sector='指数',kind='指数',day=self.day,updated=self.day,price=1,notices=1,r5=1,r20=2,ai=dict(asof=self.day,quantiles={'20':[-3,1,4]}),terms=dict(zeroEntry=True,buy='开放申购',sell='开放赎回',sip='支持',ceiling='无限额',buyConfirm='T+1',sellConfirm='T+1',sipMin='10元',minKeep='1份',minSell='1份',fees=[['小于7天','1.50%'],['大于等于7天','0.00%']]))
        self.funds={'000001':self.f}
    def check(self,action,h=10,m=0):
        r=decide(self.c,self.funds,self.day,datetime(2026,12,29,h,m))
        self.assertEqual(r['decision']['action'],action,r['reasons'])
        if action!='sip':self.assertEqual(r['review'],0)
        return r
    def hold(self,qty,cost,day='2026-12-01'):
        self.c['lots'].append(dict(code='000001',qty=qty,cost=cost,date=day))
        self.c['cash']-=cost
    def test_windows(self):
        self.check('wait',8)
        self.assertEqual(self.check('sip',14,44)['review'],100)
        self.assertEqual(self.check('wait',14,45)['decision']['nextWindow'],'2026-12-30')
        self.assertEqual(str(offset(date(2026,12,31),1)),'2027-01-04')
        self.c['next']='2027-01-02'
        self.assertEqual(self.check('wait')['decision']['nextWindow'],'2027-01-04')
    def test_budget(self):
        self.c['loss']=10
        self.assertEqual(self.check('sip')['review'],86.95)
        self.c['loss']=1
        self.check('pause')
        self.c['loss']=0
        self.check('pause')
    def test_exit_fee(self):
        self.hold(120,100,self.day)
        self.assertEqual(self.check('pause')['net'],18.2)
        self.assertEqual(self.check('pause')['decision']['feeDrop'],dict(day='2027-01-05',saving=1.8))
        self.c['lots'][0]['date']='2026-12-22'
        a=self.check('profit')['decision']['sale'][0]
        self.assertEqual(a['proceeds'],120)
        self.f['terms']['sell']='暂停'
        self.assertIsNone(self.check('profit')['decision']['sale'][0]['proceeds'])
    def test_reduce(self):
        self.hold(400,400)
        self.assertEqual(self.check('trim')['decision']['sale'][0]['quantity'],100)
        self.c['breach']=True
        self.assertEqual(self.check('exit')['decision']['sale'][0]['quantity'],400)
    def test_settle(self):
        self.c.update(frozen=100,cash=900)
        self.check('settle')
        self.c.update(frozen=0,transit=120)
        self.check('settle')
        self.c.update(transit=0,cash=1020)
        self.check('done')
    def test_data(self):
        self.funds['000002']=dict(deepcopy(self.f),code='000002',sector='其他')
        for key,value in [('ai',None),('day','2026-12-24'),('day','2026-12-30'),('r20',-1),('r5',0),('observations',12),('terms',{})]:
            saved=self.f[key];self.f[key]=value
            self.assertEqual(self.check('pause')['decision']['ranked'][0]['code'],'000002')
            self.f[key]=saved
        self.f['ai']['quantiles']['20'][0]=-12
        self.check('pause')
        self.f['ai']['quantiles']['20']=[-3,-2,0]
        self.check('pause')
    def test_date_guards(self):
        self.hold(70,100)
        self.check('exit')
        self.f['day']='2026-12-20'
        self.assertIsNone(self.check('pause')['net'])
        self.c.update(due='2027-01-04')
        self.check('exit')
    def test_fees(self):
        t=self.f['terms']
        t['fees']=[['小于7天','1.5%'],['大于等于7天，小于30天','0.5%'],['大于等于30天','0%']]
        self.assertEqual(rate(t,7),.005)
        t['fees'].pop(1)
        self.assertIsNone(rate(t,0))

    def test_stopped_with_open_position(self):
        self.c['stopped']=True
        self.check('stopped')
        self.hold(121,100)
        self.check('profit')
        self.c['breach']=True
        self.check('exit')

    def test_shared_cash_and_risk(self):
        from backend.schedules import evaluate
        self.funds['000002']=dict(deepcopy(self.f),code='000002')
        self.c.update(interval=7,additional=[dict(code='000002',next=self.day,interval=14,instalment=100,stopped=False)],reserve=850)
        def get():return evaluate(self.c,self.funds,self.day,datetime(2026,12,29,10))
        m=get()
        self.assertEqual(m['review'],150)
        self.assertEqual([r['review'] for r in m['schedules']],[100,50])
        self.assertEqual(m['decision']['afterStress'],-17.25)
        self.c.update(reserve=0,loss=14)
        m=get()
        self.assertEqual(m['review'],121.73)
        self.assertGreaterEqual(m['decision']['afterStress'],-14)
        self.c['additional'][0]['next']='2026-12-28'
        self.assertEqual([r['review'] for r in get()['schedules']],[21.73,100])
        self.c['additional'][0]['stopped']=True
        self.assertEqual([r['review'] for r in get()['schedules']],[100,0])
        self.c['additional'][0]['stopped']=False
        self.f['r5']=-2
        self.assertEqual([r['review'] for r in get()['schedules']],[0,100])
        self.c['breach']=True
        self.assertEqual(get()['review'],0)

    def test_news_requires_confirmation(self):
        self.f['ai']['quantiles']['5']=[-4,1,6]
        self.f['events']=dict(risks=2)
        self.check('sip')
        self.f['ai']['quantiles']['5']=[-4,-1,2]
        self.check('pause')
        self.f['events']=dict(risks=1)
        self.check('sip')
        self.f['events']['warning']='暂停申购'
        self.check('pause')
    def test_archived_overseas_does_not_advance_deadline(self):
        from backend.schedules import evaluate
        self.c.update(interval=7)
        today=datetime(2026,12,29,10)
        original=evaluate(self.c,self.funds,self.day,today)
        self.funds['000002']=dict(deepcopy(self.f),code='000002',kind='海外')
        self.c['additional']=[dict(code='000002',instalment=100,interval=7,stopped=True,next=self.day)]
        new=evaluate(self.c,self.funds,self.day,today)
        self.assertEqual((new['last'],new['review']),(original['last'],original['review']))
        self.assertNotIn('000002',new['navDays'])
