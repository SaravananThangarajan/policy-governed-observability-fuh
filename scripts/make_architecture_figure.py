"""Regenerate the conceptual manuscript architecture diagram; no data or simulation are used."""
import pathlib
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
fig,ax=plt.subplots(figsize=(8.6,5.5),dpi=300); ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off'); fig.patch.set_facecolor('white'); ax.set_position([.015,.015,.97,.97]);
blue='#edf2f6'; gold='#f7f1e6'; gray='#f4f4f4'; edge='#41536a'; ink='#14253a'
def box(x,y,w,h,lines,fill=blue,fs=10):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.008,rounding_size=0.012',facecolor=fill,edgecolor=edge,linewidth=1.2)); ax.text(x+w/2,y+h/2,lines,ha='center',va='center',fontsize=fs,color=ink,linespacing=1.24)
def arr(pts,label=None,lp=None,dash=False):
 for i in range(len(pts)-2):ax.plot([pts[i][0],pts[i+1][0]],[pts[i][1],pts[i+1][1]],color=edge,lw=1.15,ls='--' if dash else '-',zorder=2)
 ax.add_patch(FancyArrowPatch(pts[-2],pts[-1],arrowstyle='-|>',mutation_scale=11,color=edge,lw=1.15,linestyle='--' if dash else '-',shrinkA=0,shrinkB=0,zorder=2))
 if label:ax.text(*lp,label,ha='center',va='center',fontsize=8.2,color=ink,bbox={'facecolor':'white','edgecolor':'none','pad':1.2})
box(.035,.80,.285,.12,'Health plan\nClaims-derived episode list N',gray)
box(.38,.78,.35,.16,'Connected clinical holders\nHospital • CMHC • Part 2 program\nLocal policy enforcement')
box(.79,.80,.18,.12,'Nonconnected\npractice',gray,9.4);ax.text(.88,.765,'Outside exchange scope',ha='center',va='center',fontsize=8,color=edge)
box(.035,.53,.285,.14,'Measurement service\nPermitted encounters\nObserved numerator m')
box(.38,.53,.35,.14,'Holder-local reconciliation\nSeparate authority assumed\nWithheld-event tokens + bases',gold)
box(.79,.53,.18,.14,'Consent registry\n+ holder query\naudit evidence',gray,9.4)
box(.38,.26,.59,.155,'Broker\nToken-list check, deduplication, consent-state reconciliation\nSuppressed counts / ranges; flags; widening allowance',gold,9.5)
box(.035,.045,.935,.125,'FHIR MeasureReport\nUnchanged observed score + conditional connected-source bounds\nAscertainment strata, policy context, integrity flags and point-estimate withholding',blue,10)
arr([(.177,.80),(.177,.67)],'denominator',(.177,.735)); arr([(.32,.60),(.345,.60),(.345,.82),(.38,.82)],'queries',(.35,.735));arr([(.38,.79),(.335,.70),(.29,.67)])
arr([(.555,.78),(.555,.67)]);arr([(.555,.53),(.555,.415)]);arr([(.88,.53),(.88,.415)])
# route episode list directly to broker around left side, then enter broker from left
arr([(.035,.86),(.015,.86),(.015,.36),(.38,.36)],'episode list',(.19,.36),dash=True)
arr([(.32,.55),(.35,.55),(.35,.30),(.38,.30)],'open episodes',(.27,.45),dash=True)
arr([(.177,.53),(.177,.17)]);arr([(.675,.26),(.675,.17)])
# white label ensures crossing lines distinguish flows; no sensitive data outside scope
out = pathlib.Path('v110_outputs/figures'); out.mkdir(parents=True, exist_ok=True)
fig.savefig(out / 'fig1_architecture.png', dpi=300, facecolor='white')
from PIL import Image
with Image.open(out / 'fig1_architecture.png') as image:
    rgb = image.convert('RGB')
rgb.save(out / 'fig1_architecture.png', dpi=(300,300))
plt.close(fig)
