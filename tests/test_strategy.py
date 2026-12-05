import unittest
from sentinelmm.models import *
from sentinelmm.strategies import Maker
from sentinelmm.adapter import TournamentAdapter
from sentinelmm.simulator import *

class StrategyTests(unittest.TestCase):
    def view(self,step=0,mid=10000,flow=0,remaining=100):return MarketView(step,mid,mid-6,mid+6,30,30,flow,remaining)
    def test_inventory_skew_and_limits(self):
        flat=Maker().quotes(self.view(),AccountView(0,10000,60,False))
        long=Maker().quotes(self.view(),AccountView(60,10000,60,False))
        self.assertTrue(all(q.side==SELL for q in long));self.assertLess(long[0].price,flat[1].price)
    def test_halt_and_horizon(self):
        self.assertEqual(Maker().quotes(self.view(),AccountView(1,10000,60,True)),[])
        q=Maker().quotes(self.view(remaining=1),AccountView(-3,10000,60,False));self.assertTrue(all(o.side==BUY and o.qty<=3 for o in q))
    def test_toxicity_reacts_causally(self):
        m=Maker();a=AccountView(0,10000,60,False)
        m.quotes(self.view(),a); initial=m.last_toxicity
        for i in range(1,20):m.quotes(self.view(i,10000-10*i,-20),a)
        self.assertGreater(m.last_toxicity,initial);self.assertLess(m.f.pressure,0)
    def test_adapter_idempotent_and_ordered(self):
        a=AccountView(0,10000,60,False);t=TournamentAdapter();v=self.view(1)
        self.assertEqual(t.on_snapshot(v,a),t.on_snapshot(v,a))
        with self.assertRaises(ValueError):t.on_snapshot(self.view(0),a)
        with self.assertRaises(ValueError):t.on_snapshot(self.view(1,10001),a)
    def test_snapshot_validation(self):
        with self.assertRaises(ValueError):TournamentAdapter().on_snapshot(self.view(),AccountView(61,0,60,False))
    def test_seed_determinism_excluding_wall_clock(self):
        tape=generate_tape(123,150,'mixed');self.assertEqual(tape,generate_tape(123,150,'mixed'))
        a=simulate(tape,MODES,trace=True);b=simulate(tape,MODES,trace=True)
        self.assertEqual(a['history'],b['history']);self.assertEqual(a['fills'],b['fills'])
    def test_adversarial_and_unseen_seeds(self):
        for s in SCENARIOS:
            with self.subTest(s=s):
                r=simulate(generate_tape(98765,300,s),MODES,trace=True)
                self.assertEqual(r['invariant_violations'],0)
                for m in MODES:
                    self.assertTrue(all(abs(row['agents'][m]['inventory'])<=60 for row in r['history']))
                    self.assertLessEqual(r['metrics'][m]['fill_rate'],1)
    def test_high_fee_and_low_limits(self):
        r=simulate(generate_tape(1,300,'volatile'),MODES,RiskConfig(position_limit=2,order_limit=1,fee_per_lot=10))
        self.assertEqual(r['invariant_violations'],0)
    def test_empty_side_liquidity(self):
        tape=[Tick(10000,1,1,BUY,40,'noise',100) for _ in range(50)]
        self.assertEqual(simulate(tape,MODES)['invariant_violations'],0)
