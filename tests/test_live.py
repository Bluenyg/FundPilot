from unittest import TestCase
from backend.portfolio import update,evaluate,market,warehouse
from copy import deepcopy
class Live(TestCase):
    def setUp(self):
        with warehouse() as c:self.f=market(c)
        self.day='2026-12-29'
        self.cfg=update(None,dict(action='start',amount=1000,goal=20,code='005658',reserve=500,due='2027-03-29',stress=10,interval=7,next=None,loss=30,buffer=0,instalment=100,rigid=False,qty=0),self.day)
    def book(self,action,amt,q=0):
        self.cfg=update(deepcopy(self.cfg),dict(action=action,code='005658',amount=amt,qty=q,date=self.day),self.day)
    def test_settlement(self):
        self.book('freeze',150)
        self.assertEqual(evaluate(self.cfg,self.f,self.day)['pnl'],0)
        self.book('buy',130,100)
        self.assertEqual(self.cfg['cash'],870)
        self.book('sell',140,100)
        a=evaluate(self.cfg,self.f,self.day)
        self.assertEqual(a['pnl'],10)
        self.assertEqual(self.cfg['transit'],140)
        self.book('paid',140)
        self.assertEqual(self.cfg['cash'],1010)
        with self.assertRaises(ValueError):self.book('paid',140)
    def test_flow(self):
        self.book('deposit',250);self.book('withdraw',40)
        self.assertEqual(evaluate(self.cfg,self.f,self.day)['pnl'],0)
        self.book('dividend',12)
        self.assertEqual(evaluate(self.cfg,self.f,self.day)['pnl'],12)
    def test_fifo(self):
        self.book('buy',100,40);self.book('buy',200,100);self.book('sell',70,50)
        self.assertEqual(self.cfg['lots'][0]['cost'],180)
        with self.assertRaises(ValueError):self.book('sell',170,91)
    def test_guards(self):
        self.book('freeze',200);self.book('cancel',0)
        self.assertEqual(self.cfg['cash'],1000)
        with self.assertRaises(ValueError):self.book('withdraw',1500)
        self.cfg['breach']=True
        self.assertEqual(evaluate(self.cfg,self.f,self.day)['review'],0)
    def test_stale(self):
        self.f['005658']['day']='2020-01-01'
        self.assertEqual(evaluate(self.cfg,self.f,self.day)['review'],0)
