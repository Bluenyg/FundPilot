from datetime import datetime
from unittest import TestCase
from backend.outlook import match_news, sectors, thresholds
from backend.warehouse import Z

class Outlook(TestCase):
    def setUp(self):
        self.now=datetime(2026,12,30,12,tzinfo=Z)
        self.f=dict(code='000001',sector='芯片',group='科技',terms={'sell':'开放赎回'})
    def news(self,headline,code='',pub='2026-12-30 11:00',seen='2026-12-30T11:30:00+08:00'):
        return dict(url='https://example.org/news',source='test',headline=headline,published=pub,seen=seen,code=code)
    def test_dedup_and_timing(self):
        rows=[self.news('半导体需求下滑'),self.news('半导体需求下滑！'),self.news('半导体增长',pub='2026-12-30 13:00'),
              self.news('芯片大跌',seen='2026-12-30T13:00:00+08:00'),self.news('银行大跌'),self.news('芯片增长',pub='2026-12-25')]
        r=match_news(self.f,rows,self.now)
        self.assertEqual((r['risks'],r['total']),(1,1))
    def test_product_notice(self):
        pause=self.news('暂停申购的公告','000001')
        self.assertTrue(match_news(self.f,[pause],self.now)['warning'])
        self.assertIsNone(match_news(self.f,[self.news('恢复申购','000001'),pause],self.now)['warning'])
        self.assertIsNone(match_news(self.f,[self.news('暂停申购','000002')],self.now)['warning'])
    def test_breadth(self):
        funds={k:dict(self.f,observations=60,code=k) for k in 'abc'}
        rows=[dict(code=k,day='2026-12-29',r5=1,r20=2,low=-3,mid=.1,errors=[]) for k in funds]
        rows[2]['day']='2026-12-28'
        g=sectors(rows,funds,{'a'})[0]
        self.assertEqual((g['phase'],g['n'],g['representative']),('趋势延续',2,'b'))
        rows[1]['r20']=-1
        self.assertNotEqual(sectors(rows,funds,set())[0]['phase'],'趋势延续')
    def test_exit_math(self):
        m=dict(positions=[dict(code='000001',stale=False,qty=100,cost=99,value=100,rate=.01)],decision={'netGap':9.90},breach=False)
        def get():return thresholds(m,dict(frozen=0,transit=0),{'000001':self.f})
        self.assertEqual(get()['000001'],dict(gain=0,cost=99,breakEven=1,target=1.1))
        m['positions'][0]['stale']=True
        self.assertFalse(get())
