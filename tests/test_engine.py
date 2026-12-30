import unittest
from backend.engine import *
from backend.market import catalog,history
p=dict(created='2026-01-01',due='2026-04-01',goal=20,capital=1000,loss=30,stress=10,buffer=0,budget=300,reserve=700,rigid=False,trail=False,fee=1.5,extra=0,delay=0,code='005658')
d=date(2025,1,1)
days=[d+timedelta(days=i) for i in range(140) if (d+timedelta(days=i)).weekday()<5]
data=(days,[1]*len(days),[0]*len(days))
class Tests(unittest.TestCase):
    def test_fifo(self):
        lots=[dict(date=d-timedelta(days=n),qty=100,cost=100) for n in (7,6)]
        self.assertEqual(fifo(lots,120,1,d),(119.7,.3,120))
        self.assertEqual(lots[0]['qty'],80)
    def test_partial(self):
        lots=[dict(date=d-timedelta(days=30),qty=1000,cost=1000)]
        net,fee,cost=fifo(lots,700,1.115,d)
        self.assertEqual((net,cost,money(lots[0]['qty']*1.115)),(780.5,700,334.5))
    def test_limit(self):
        self.assertEqual(limit(dict(p,buffer=3),-6,150,20),40)
        self.assertEqual(limit(dict(p,buffer=3,stress=15),-6,150,20),0)
    def test_cash(self):
        r=replay(dict(p,loss=0,extra=200,extraDay=30),data,d,'once')
        self.assertEqual((r['invested'],r['cash'],r['pnl'],r['success']),(0,1200,0,False))
    def test_rejection(self):
        for ratio in [0,.5,1]:
            r=replay(p,data,d,'once',accept=ratio)
            self.assertEqual((r['invested'],r['cash'],r['worst']),(300*ratio,1000,0))
    def test_hold(self):
        prices=list(data[1]);prices[4]=.8
        r=replay(p,(days,prices,data[2]),d,'once')
        self.assertTrue(r['breach'] and not r['success'])
        self.assertEqual(r['orders'][1]['accepted'],str(days[5]))
    def test_replay(self):
        for meta in catalog().values():
            series=history(meta['sha'])
            r=replay(p,series,d,'split')
            self.assertEqual(r,replay(p,series,d,'split'))
            self.assertAlmostEqual(r['realized'],r['pnl'],places=2)
    def test_holiday(self):
        r=replay(p,data,days[2],'once')
        self.assertEqual(r['orders'][0]['accepted'],str(days[5-2]))
