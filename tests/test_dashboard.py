import json
import unittest
from sentinelmm.dashboard import page
from sentinelmm.simulator import simulate, generate_tape, MODES

class DashboardTests(unittest.TestCase):
    def test_trace_is_read_only_and_consistent(self):
        tape=generate_tape(42,100,'mixed')
        traced=simulate(tape,MODES,trace=True)
        plain=simulate(tape,MODES)
        for name in MODES:
            a,b=traced['metrics'][name],plain['metrics'][name]
            self.assertEqual({k:v for k,v in a.items() if not k.startswith('strategy_p')},
                             {k:v for k,v in b.items() if not k.startswith('strategy_p')})
        ids=[]
        for row in traced['history']:
            bids,asks=row['book']['bids'],row['book']['asks']
            self.assertTrue(all(q>0 for _,q in bids+asks))
            self.assertEqual(bids,sorted(bids,reverse=True))
            self.assertEqual(asks,sorted(asks))
            if bids and asks:self.assertLess(bids[0][0],asks[0][0])
            ids.extend(f['id'] for f in row['fills'])
            self.assertEqual(row['total_fills'],len(ids))
            self.assertTrue(row['checked'])
        self.assertEqual(len(set(ids)),traced['fills'])
        self.assertEqual(len(ids),traced['fills'])
    def test_html_contains_embedded_replay_and_escapes_script(self):
        html=page([],{'scenario':'</script>'})
        self.assertNotIn('__DATA__',html)
        self.assertIn(r'\u003c/script>',html)
        self.assertIn('"history":[]',html)
        self.assertIn('"history":null',page())
