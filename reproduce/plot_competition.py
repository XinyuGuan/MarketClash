from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from results import budgets_and_edits

gaps, effects = budgets_and_edits()
medians = [np.median(gaps[k]) for k in ("cross","panel","solo")]
draws = np.random.default_rng(2026121133).integers(8,size=(20000,8))
intervals = []
for k in ("current","past","panel","solo"):
    runs = np.asarray(effects[k])
    gains = runs[draws].mean(axis=1)
    intervals.append((runs.mean(), *np.quantile(gains, [.025,.975])))
print("Mean and bootstrap endpoints", np.round(intervals,2))
folder = Path.cwd()
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12.1,
                     'axes.spines.top':False,'axes.spines.right':False,
                     'axes.spines.left':False,'axes.spines.bottom':False,
                     'pdf.fonttype':42})
fig=plt.figure(figsize=(10.5,3.34))
axes=[fig.add_axes([.164,.24,.31,.53]),fig.add_axes([.679,.24,.309,.53])]
ink='#12212e';blue='#006495';orange='#ba4805'
for i, (ax,x,title,sub) in enumerate(zip(axes,[.005,.520],['A  Competition vs. independent development','B  Gains from revisions during competition'],['Median paired difference ($/day), 96 blocks','Mean gain per revision ($/day), 8 runs'])):
    fig.text(x,.948,title,fontsize=12.7,fontweight='bold',color=ink,va='top')
    fig.text(x,.820,sub,fontsize=12.1,color='#354659',va='top')
    ax.tick_params(axis='x',length=0,pad=6,colors=ink,labelsize=11.8)
    ax.tick_params(axis='y',length=0,pad=6,colors=ink,labelsize=12.1)
    ax.set_axisbelow(True)
    ax.grid(axis='x',color='#dae1e5',lw=.8)
    ax.axvline(0,color='#788790',lw=1.2)
a,b=axes
a.set_xlim(-123,56)
a.set_ylim(-.50,2.55)
a.set_yticks([2,1,0],['Direct play','Fixed panel','Solo'])
a.set_xticks([-100,-50,0,50])
for y,v in zip([2,1,0],medians):
    c=blue if v>0 else orange
    a.barh(y,v,height=.41,color=c)
    a.text(v+3 if v>0 else v/2,y,f'{v:+.1f}'.replace('-', '−'),ha='left' if v>0 else 'center',va='center',color=c if v>0 else 'white',fontsize=11.8,fontweight='bold')
b.set_xlim(-1,91)
b.set_ylim(-.5,3.55)
b.set_yticks([3,2,1,0],['Latest opponent','Past opponents','Fixed panel','Solo'])
b.set_xticks([0,20,40,60,80])
for y,(v,lo,hi) in zip([3,2,1,0],intervals):
    b.errorbar(v,y,xerr=[[v-lo],[hi-v]],fmt='o',markersize=7.8,capsize=4.0,capthick=1.8,elinewidth=2,color=blue)
    b.text(v+2.9,y+.105,f'{v:+.1f}',fontsize=11.5,color=blue,fontweight='bold',va='bottom',ha='left')
fig.text(.163,.029,'Positive values favor competition',ha='left',fontsize=11.8,color='#354659')
fig.text(.679,.029,'Bars show 95% bootstrap intervals',ha='left',fontsize=11.8,color='#354659')
for fmt in ['pdf','png']:
    fig.savefig(folder/f'competition.{fmt}',dpi=240,facecolor='white',bbox_inches='tight',pad_inches=.04)
