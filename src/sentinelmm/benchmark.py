"""Paired held-out seeds, disjoint from development seed 42; no latency claims across hardware."""
import platform, sys, os
from statistics import mean, stdev
from math import sqrt
from .simulator import generate_tape, simulate, SCENARIOS, MODES

def benchmark(risk, steps=1000, seeds=(101,202,303,404,505)):
    rows=[]
    for scenario in SCENARIOS:
        for seed in seeds:
            tape=generate_tape(seed,steps,scenario)
            for m in MODES:
                result=simulate(tape,(m,),risk)
                rows.append({'scenario':scenario,'seed':seed,'agent':m,**result['metrics'][m], 'violations':result['invariant_violations']})
    summary={}
    for m in MODES:
        selected=[r for r in rows if r['agent']==m]
        summary[m]={'mean_pnl':round(mean(r['pnl'] for r in selected),2),'mean_drawdown':round(mean(r['max_drawdown'] for r in selected),2),
                    'profitable_runs':sum(r['pnl']>0 for r in selected),'runs':len(selected),'halts':sum(r['halted'] for r in selected),
                    'mean_markout_3_ticks':round(mean(r['markout_3_ticks'] for r in selected if r['markout_3_ticks'] is not None),4) if any(r['markout_3_ticks'] is not None for r in selected) else None}
    paired={}
    for baseline in MODES[1:]:
        s={(r['scenario'],r['seed']):r['pnl'] for r in rows if r['agent']=='sentinel'}
        b={(r['scenario'],r['seed']):r['pnl'] for r in rows if r['agent']==baseline}
        ds=[s[k]-b[k] for k in s]; avg=mean(ds); se=stdev(ds)/sqrt(len(ds)) if len(ds)>1 else 0
        paired[baseline]={'mean_delta':round(avg,2),'wins':sum(d>0 for d in ds),'pairs':len(ds),'descriptive_normal_95_interval':[round(avg-1.96*se,2),round(avg+1.96*se,2)]}
    scenarios={s:{m:round(mean(r['pnl'] for r in rows if r['scenario']==s and r['agent']==m),2) for m in MODES} for s in SCENARIOS}
    scale={}
    for n in (steps,steps*10):
        r=simulate(generate_tape(909,n,'mixed'),MODES,risk)
        scale[str(n)]={k:r[k] for k in ('elapsed_seconds','steps_per_second','event_p50_us','event_p95_us','event_p99_us','invariant_violations')}
    return {'environment':{'python':sys.version.split()[0],'platform':platform.platform(),'cpu_count':os.cpu_count(),'processor':platform.processor() or 'not reported'},'steps_per_run':steps,'seeds':list(seeds),'summary':summary,'paired':paired,'scenarios':scenarios,'scale':scale,'rows':rows}
