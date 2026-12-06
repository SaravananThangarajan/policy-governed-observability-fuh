"""Robustness sweep over generating rates near illustrative category cut points.

Purpose: test threshold-localized classification disagreement without choosing one
favorable baseline. All data synthetic. Same vectorized generator as the main study.
No real-world risk, FHIR conformance, or governance authorization is inferred.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pgo import sim

PI, S = .08, .9
TARGETS = [round(x, 2) for x in np.r_[np.arange(.35,.501,.01),np.arange(.55,.711,.01)]]

def sweep(N=1413,reps=4000,seed=20261204,targets=TARGETS,rho=0):
    rng = np.random.default_rng(seed)
    out=[]
    for target in targets:
        base=target/(1-PI+PI*S)
        raw=sim.simulate(N,reps,base,S,PI,weights=(.5,.5),withhold=(rho,rho),
                         connected=(True,True), rng=rng)
        est=sim.estimators(raw,N)
        truth=sim.band(est['truth'])
        e0=(sim.band(est['tier0'])!=truth)
        e2=(sim.band(est['tier2_s1'])!=truth)
        out.append({
            'generating_rate':target,
            'target_event_probability_no_optout':base,
            'N':N,'replicates':reps,'record_withholding':rho,
            'tier0_category_disagreement':round(float(e0.mean()),6),
            'tier2_category_disagreement':round(float(e2.mean()),6),
            'tier0_disagreements':int(e0.sum()),
            'tier2_disagreements':int(e2.sum()),
            'tier0_mean_shortfall_pp':round(float(np.mean((est['truth']-est['tier0'])*100)),4),
            'tier2_mean_error_pp':round(float(np.mean((est['tier2_s1']-est['truth'])*100)),4)
        })
    return out

def figure(rows,path):
    fig,axs=plt.subplots(1,2,figsize=(10.4,3.9),sharey=True)
    for ax,lo,hi,T in zip(axs,(.35,.55),(.50,.71),(.4,.6)):
        sub=[r for r in rows if lo-1e-8<=r['generating_rate']<=hi+1e-8]
        xs=[100*r['generating_rate'] for r in sub]
        a=[100*r['tier0_category_disagreement'] for r in sub]
        b=[100*r['tier2_category_disagreement'] for r in sub]
        ax.plot(xs,a,label='Conventional report',linewidth=2,marker='o',markersize=3.5)
        ax.plot(xs,b,label='Broker-assisted, s = 1',linewidth=2,marker='s',markersize=3.5,linestyle='--')
        ax.axvline(100*T,color='.4',linewidth=1.0,linestyle=':')
        # Analytical region where expected observed mean is below the threshold.
        upper=T*(1-PI+PI*S)/(1-PI)
        ax.axvspan(100*T,100*upper,alpha=.13,color='.5')
        ax.text(100*T+.18,91,'Expected crossing region',fontsize=7.7,rotation=90,va='top')
        ax.set_xlim(100*lo,100*hi)
        ax.set_ylim(-2,102)
        ax.set_title(f'Illustrative {int(100*T)}% threshold',loc='left',fontsize=10)
        ax.set_xlabel('Generating outcome rate (%)')
        ax.grid(axis='y',alpha=.18)
        ax.spines[['right','top']].set_visible(False)
    axs[0].set_ylabel('Disagreement with realized synthetic category (%)')
    axs[1].legend(loc='upper right',fontsize=8,frameon=False)
    fig.suptitle('Classification disagreement concentrates near thresholds; it is not a constant risk',fontsize=11,y=1.02)
    fig.text(.01,-.02,'N=1,413; 4,000 synthetic replicates per rate; 8% opt-out (s=0.9); no additional withholding. '
             'Shading: expected downward crossing region; cut points are hypothetical.',fontsize=8)
    fig.tight_layout()
    fig.savefig(path.with_suffix('.png'),dpi=250,bbox_inches='tight')
    fig.savefig(path.with_suffix('.pdf'),bbox_inches='tight')
    plt.close(fig)

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',default='outputs');a=p.parse_args()
    out=Path(a.out);(out/'figures').mkdir(exist_ok=True,parents=True);(out/'results').mkdir(exist_ok=True,parents=True)
    rows=sweep()
    controls={
        'lower_threshold_expected_crossing_upper':.4*(1-PI+PI*S)/(1-PI),
        'upper_threshold_expected_crossing_upper':.6*(1-PI+PI*S)/(1-PI),
        'source':'pgo.sim.simulate; conditional synthetic sweep independent of figure selection',
        'parameters':{'pi':PI,'s':S,'N':1413,'reps_per_rate':4000,'rho':0,'seed':20261204},
        'grid':rows
    }
    (out/'results'/'flip_zone.json').write_text(json.dumps(controls,indent=2)+'\n')
    # Flat CSV of the same grid, for readers who do not parse JSON.
    import csv
    with open(out/'results'/'flip_zone.csv','w',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    figure(rows,out/'figures'/'fig_flip_zone')
    # Supplementary Figure S1 is the parameter-selected withholding sweep that
    # scripts/monte_carlo.py writes as fig_band_misclassification; publish it
    # under its supplement name so the manuscript reference resolves.
    import shutil
    for ext in ('.png','.pdf'):
        src=out/'figures'/('fig_band_misclassification'+ext)
        if src.exists():
            shutil.copyfile(src,out/'figures'/('supplement_figure_S1_parameter_selected'+ext))
    for r in rows:
        print(f"{100*r['generating_rate']:.0f}%: Tier0 {100*r['tier0_category_disagreement']:.1f}%  Tier2 {100*r['tier2_category_disagreement']:.1f}%  shortfall {r['tier0_mean_shortfall_pp']:.2f}pp")

if __name__=='__main__':main()
