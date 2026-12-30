from unittest import TestCase
from unittest.mock import patch
from contextlib import closing
from copy import deepcopy
from datetime import datetime,date,timedelta
import sqlite3
from backend.opportunity import signal,rank_candidates
from backend.decision import inspect,decide
from backend.outlook import sectors,match_news
from backend.warehouse import Z
from research.forward import track

class Research(TestCase):
    def setUp(self):
        self.now=datetime(2026,12,29,11,tzinfo=Z)
        d=self.now.date().isoformat()
        self.f=dict(code='000001',day=d,updated=d,group='科技',sector='芯片',name='芯片',kind='行业',r5=-1,r20=-8,observations=61,notices=1,
           line=[100]*55+[88,88,90,91,92,91],
           terms=dict(zeroEntry=True,buy='开放申购',sell='开放赎回',sip='支持',ceiling='无限额',buyConfirm='T+1',sellConfirm='T+1',sipMin='10元',fees=[['小于7天','1.50%'],['大于等于7天','0.00%']]),
           ai=dict(asof=d,quantiles={'5':[-2,.3,3],'20':[-5,2,8],'60':[-8,3,12]}))
        self.cfg=dict(code='000001',principal=1000,cash=1000,lots=[],frozen=0,transit=0,pendingCode='',breach=False,due='2027-03-29',stress=10,next=d,instalment=100,reserve=700,goal=20,loss=30,buffer=0,rigid=False)
    def mark(self):
        return decide(self.cfg,{'000001':self.f},self.f['day'],self.now)
    def test_recovery_is_not_permission(self):
        self.assertTrue(signal(self.f)['rebound'])
        self.assertEqual(self.mark()['review'],0)
        self.f['recovery']=dict(rank=1,count=50,lowRank=2,lowCount=9,enabled=True,reversal=True,low=True,position=20,draw=-10)
        self.assertEqual(self.mark()['review'],25)
        self.f['recovery']['lowRank']=6
        self.assertEqual(self.mark()['review'],0)
        self.f['recovery']['lowRank']=2
        self.cfg['reserve']=995
        self.assertEqual(self.mark()['review'],0)
        self.cfg['reserve']=0
        self.cfg['breach']=True
        self.assertEqual(self.mark()['review'],0)
    def test_market_independent_of_fees(self):
        f=self.f;f['terms']['zeroEntry']=False
        funds={f['code']:f}
        rows=[inspect(f,self.now.date(),10)]
        self.assertTrue(rows[0]['trade'])
        self.assertEqual(rank_candidates(rows,funds,set()),['000001'])
        info=sectors(rows,funds,set())[0]
        self.assertIsNone(info['representative'])
        self.assertEqual(info['watch'],'000001')
        self.assertEqual(self.mark()['review'],0)
        self.assertEqual(rank_candidates(rows,funds,{'000001'}),[])
        f['ai']['asof']='2026-12-25'
        self.assertFalse(signal(f)['rebound'])
        self.assertEqual(rank_candidates(rows,funds,set()),[])
    def test_exit_charge(self):
        self.f.update(r5=1,r20=1)
        self.f['terms']['fees'][1][1]='0.50%'
        self.assertEqual(self.mark()['review'],100)
        self.f['ai']['quantiles']['20'][1]=.2
        self.assertEqual(self.mark()['review'],0)
    def test_weak_model_does_not_change_rank(self):
        a=self.f;b=dict(deepcopy(a),code='000002')
        b['ai']['quantiles']['20'][1]=1
        b['recovery']=dict(rank=1,count=2,enabled=False,position=15,draw=-9)
        funds={f['code']:f for f in [a,b]}
        checks=[inspect(f,self.now.date(),10) for f in funds.values()]
        self.assertEqual(rank_candidates(checks,funds,set()),['000001','000002'])
    def test_sentiment(self):
        item=dict(code='',headline='半导体行业情况',source='test',published='2026-12-29',seen='2026-12-29',url='https://example.org/n',tone=dict(label='偏消极',margin=-.85))
        result=match_news(self.f,[item,item],self.now)
        self.assertEqual((result['analyzed'],result['risks']),(1,1))
    def test_forward_delay(self):
        with closing(sqlite3.connect(':memory:')) as c, patch('research.forward.market',return_value={'000001':self.f}):
            c.execute('create table navs(code text,day text,change real)')
            track(c,self.now.isoformat());track(c,self.now.isoformat())
            self.assertEqual(c.execute('select count(*) from forward_checks').fetchone()[0],1)
            for i in range(22):
                d=(self.now+timedelta(days=i)).date().isoformat()
                c.execute('insert into navs values(?,?,?)',('000001',d,90 if i<2 else 1))
            track(c,(self.now+timedelta(days=20)).isoformat())
            self.assertIsNone(c.execute('select gross from forward_checks').fetchone()[0])
            track(c,(self.now+timedelta(days=21)).isoformat())
            self.assertAlmostEqual(c.execute('select gross from forward_checks').fetchone()[0],(1.01**20-1)*100,3)
