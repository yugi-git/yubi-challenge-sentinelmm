import argparse, json
from pathlib import Path
from .models import RiskConfig
from .simulator import simulate, generate_tape, MODES, SCENARIOS
from .benchmark import benchmark
from .dashboard import page, serve

def main():
    p=argparse.ArgumentParser(description='SentinelMM market-making arena')
    p.add_argument('command',choices=['run','benchmark','serve'],nargs='?',default='run')
    p.add_argument('--seed',type=int,default=42);p.add_argument('--steps',type=int,default=1000)
    p.add_argument('--scenario',choices=SCENARIOS,default='mixed')
    p.add_argument('--config',default='config/default.json');p.add_argument('--out',default='results')
    p.add_argument('--port',type=int,default=8080);p.add_argument('--live',action='store_true')
    a=p.parse_args()
    if a.steps<2: p.error('steps must be >=2')
    risk=RiskConfig(**json.loads(Path(a.config).read_text())); out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    if a.command=='serve': serve(a.seed,a.steps,a.scenario,risk,a.port);return
    if a.command=='benchmark':
        result=benchmark(risk,a.steps); (out/'benchmark.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ('summary','paired','scale')},indent=2));return
    def live(row):
        if row['step']%100==0 or row['step']==a.steps:
            ranks=sorted(row['agents'].items(),key=lambda v:-v[1]['pnl']);print(f"event {row['step']:5d} | "+' | '.join(f"{m}: {r['pnl']:+d}" for m,r in ranks),flush=True)
    result=simulate(generate_tape(a.seed,a.steps,a.scenario),MODES,risk,trace=True,callback=live if a.live else None)
    (out/'arena.html').write_text(page(result['history'], {'seed':a.seed,'steps':a.steps,'scenario':a.scenario}));(out/'arena.json').write_text(json.dumps(result,indent=2)+'\n')
    print('\nRank  Agent          P&L   Inventory   Drawdown  Halted')
    for i,(m,r) in enumerate(sorted(result['metrics'].items(),key=lambda v:-v[1]['pnl']),1): print(f"{i:4}  {m:10} {r['pnl']:8d} {r['inventory']:11d} {r['max_drawdown']:10d}  {r['halted']}")
    print(f"{result['steps_per_second']:,.0f} events/s | invariant violations: {result['invariant_violations']} | report: {out/'arena.html'}")
if __name__=='__main__': main()
