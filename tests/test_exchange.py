import unittest
from sentinelmm.exchange import Exchange
from sentinelmm.models import *

class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.x=Exchange();self.r=RiskConfig(position_limit=10,order_limit=10,initial_cash=10000,max_drawdown=20,max_notional=50000)
        for a in ('a','b','c'):self.x.register(a,self.r)
        self.x.register('flow')
    def order(self,id,owner,side,p,q,post=True,reduce=False):
        return self.x.submit(OrderRequest(id,owner,side,p,q,post,reduce))
    def test_price_time_partial(self):
        self.order('a','a',SELL,101,4);self.order('b','b',SELL,101,5);self.order('c','c',SELL,100,3)
        self.assertEqual(self.order('t','flow',BUY,101,9,False),'filled')
        self.assertEqual([(f.maker,f.qty,f.price) for f in self.x.fills],[('c',3,100),('a',4,101),('b',2,101)])
        self.assertEqual(self.x.orders['b'].remaining,3);self.x.assert_invariants()
    def test_duplicate_replay_and_conflict(self):
        self.order('a','a',SELL,101,5);self.order('t','flow',BUY,101,3,False)
        self.assertEqual(self.order('t','flow',BUY,101,3,False),'filled')
        self.assertEqual(self.order('t','flow',BUY,101,4,False),'duplicate_conflict')
        self.assertEqual(len(self.x.fills),1);self.x.assert_invariants()
    def test_rejected_replay_stays_rejected(self):
        self.assertEqual(self.order('a','a',BUY,100,11),'order_limit')
        self.assertEqual(self.order('a','a',BUY,100,11),'order_limit')
        self.assertEqual(self.x.rejections['order_limit'],1)
    def test_pending_reservation(self):
        self.order('a','a',BUY,99,6)
        self.assertEqual(self.order('b','a',BUY,98,5),'position_limit')
        self.order('t','flow',SELL,99,4,False)
        self.assertEqual(self.order('c','a',BUY,98,5),'position_limit')
        self.assertTrue(self.x.cancel('a','a'));self.assertFalse(self.x.cancel('a','a'))
        self.assertEqual(self.order('d','a',BUY,98,5),'resting');self.x.assert_invariants()
    def test_opposite_reservations(self):
        self.order('a','a',BUY,99,10);self.order('b','a',SELL,101,10)
        self.order('t','flow',SELL,99,10,False);self.order('u','flow',BUY,101,10,False)
        self.assertEqual(self.x.accounts['a'].inventory,0);self.x.assert_invariants()
    def test_post_only_cross_self_trade_and_cancel_permissions(self):
        self.order('a','a',SELL,101,5)
        self.assertEqual(self.order('b','b',BUY,101,2),'post_only_cross')
        self.assertEqual(self.order('t','a',BUY,101,2,False),'unfilled_ioc')
        self.assertFalse(self.x.cancel('b','a'));self.assertEqual(len(self.x.fills),0);self.x.assert_invariants()
    def test_ioc_residual_does_not_rest(self):
        self.order('a','a',SELL,101,2)
        self.assertEqual(self.order('t','flow',BUY,101,5,False),'partial_ioc')
        self.assertNotIn('t',self.x.orders);self.x.assert_invariants()
    def test_invalid_values(self):
        for i,(p,q) in enumerate([(0,1),(1,0),(-1,1),(1,True),(float('nan'),1),(1.5,1)]):
            self.assertEqual(self.order(str(i),'a',BUY,p,q),'invalid_order')
    def test_fee_conservation(self):
        self.order('a','a',SELL,101,5);self.order('t','b',BUY,101,5,False)
        self.assertEqual(self.x.fee_pool,10);self.assertEqual(self.x.accounts['a'].cash,10500)
        self.x.assert_invariants()
    def test_halt_and_reduction_regression(self):
        self.order('a','a',BUY,100,8);self.order('t','flow',SELL,100,8,False)
        self.order('q','a',SELL,101,2);self.x.mark(90)
        self.assertTrue(self.x.accounts['a'].halted);self.assertFalse(self.x.accounts['a'].open_ids)
        self.assertEqual(self.order('n','a',BUY,89,1),'halted')
        self.order('b','b',BUY,89,5)
        self.assertEqual(self.order('bad','a',SELL,89,9,False,True),'invalid_reduction')
        self.assertEqual(self.order('bad2','a',BUY,89,1,False,True),'invalid_reduction')
        self.assertEqual(self.order('reduce','a',SELL,89,8,False,True),'partial_ioc')
        self.assertEqual(self.x.accounts['a'].inventory,3);self.x.assert_invariants()
    def test_cash_and_notional(self):
        self.assertEqual(self.order('a','a',BUY,10000,2),'cash_limit')
        self.assertEqual(self.order('b','a',SELL,10000,6),'notional_limit')
    def test_cancel_compaction(self):
        for i in range(100):
            self.order(str(i),'a',BUY,50+i,1);self.x.cancel_all('a')
        self.assertEqual(self.x.heaps[BUY],[]);self.assertEqual(self.x.levels[BUY],{})
